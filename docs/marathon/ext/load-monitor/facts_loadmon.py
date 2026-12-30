"""
facts_loadmon.py -- D1(负荷与强度分布) + D14(监测与数据) 的**可证伪断言**。

每条 fact 是 `check(rp: LoadParams) -> FactResult`，形如
    assert_fact(name, source, simulated, published, tolerance)

状态语义（与 A3 的 `sim/facts.py` 逐字一致）
    PASS  : |sim - published| 在容差内（数值一律**双向**夹逼）
    FAIL  : 超出容差
    SKIP  : 已知前提不满足（⛔ 绝不静默变成 PASS）
    ERROR : 依赖不可用 / 抛异常（⛔ 绝不静默变成 PASS）
SKIP 与 ERROR 都会让整轮非绿。见 run_loadmon.py。

出处分级
    REPRO  : 本包输出与**独立**发表的关系吻合（无拟合参数）
    CONFORM: 本包遵守一条发表参数/阈值/仪器定义（⛔ 不等于"复现"）
    CALIB  : 发表值只是**标定锚**（已披露 ⇒ 该条不承重）
    PRED   : 本包作出的**可测预测**（⛔ 没有文献值，⛔ 不许伪装成文献值）
    LIMIT  : ⭐ 本包的一条**已量化的限制** —— 断言的是"限制确实存在、且幅度是这么多"。
             ⚠ LIMIT 是**自退役**的：补上缺失的机制时它**会变红**，detail 里逐字写着
               "变红时应当把它改写成 REPRO"。这是设计，不是故障。

⭐ 出处级别（**本文件全表适用，⛔ 不许省略**）
    本包的全部文献出处都是 **题录级 (BIBLIOGRAPHIC)** —— 作者·期刊·年·DOI 来自
    `WebSearch` 命中（wigolo 全网层不通，见 README §0），**⛔ 我没有读全文**。
    ⇒ 凡"复现"类断言，其 `published` 值必须是**闭式值 / 阈值 / 量表定义**（可从题录级
      信息唯一确定）；凡**需要原始数据才能算的量**（相关系数、效应量、HRR），
      一律落成 CALIB（锚，⛔ 不承重）**或**根本不落成 fact。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Sequence, Tuple

import model_loadmon as R

M = R.M

SOURCE_TIER = ("题录级(BIBLIOGRAPHIC)：作者·期刊·年·DOI 取自 WebSearch 命中，"
               "⛔ 未读全文 ⇒ 数值型断言只用可唯一确定的闭式/阈值")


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


# ======================================================================
# 发表值常数（⛔ 这些**不是**模型输入 —— 它们是**期望**，故不许出现在 LoadParams 里，
#   否则"喂靶"就会去扰动期望、变成假红。喂靶只许扰动**模型输入**。）
# ======================================================================
PUB_BANISTER = ("Banister & Hamilton 1985 (题录级；式经多篇综述转述："
                "y = 0.64*e^(1.92*dHR) 男 / 0.86*e^(1.67*dHR) 女；TRIMP = D*dHR*y)")
PUB_BANISTER_EX = (PUB_BANISTER + " | 工作例(教学源转述)：90 min, HRmax 200, HRrest 60, "
                                   "HRavg 150 -> 约 128 AU ⚠ 该值**由同一闭式算出** ⇒ 循环(见 M2 detail)")
PUB_EDWARDS = ("Edwards 1993 (题录级)：区间权重 1,2,3,4,5 对应 50-60/60-70/70-80/80-90/"
               "90-100 %HRmax；TRIMP = Σ(min_i * w_i)")
PUB_FOSTER98 = ("Foster 1998 MSSE 30(7):1164-1168 doi:10.1097/00005768-199807000-00023 "
                "(题录级；逐字可核的只有三个量：session-RPE = 时长xRPE · monotony = 日均/SD · "
                "strain = 周负荷xmonotony · monotony>2.0 与 strain~6000AU 为告警切点)")
PUB_LOLLI = ("Lolli 2019 BJSM 53(15):921-922 doi:10.1136/bjsports-2017-098110 (题录级)："
             "acute 窗被**含在** chronic 窗内（部分-整体）⇒ 两条口径之间出现虚假相关"
             "(r~0.50，模拟 n=1000)；建议用 **uncoupled**")
PUB_ACWR_COUNTER = ("⭐ 同一议题的**相反**两条外部意见（⛔ 必须并记，不许只引一边）："
                    "① Windt & Gabbett 2019 BJSM 53(16):988 —— 承认 r~0.50 的虚假相关，"
                    "但仍为 ACWR 辩护；"
                    "② Coyne 2019 IJSPP 14(10):1447-1454 doi:10.1123/ijspp.2018-0874 —— "
                    "实测 coupled 与 uncoupled 之间 g=0.04-0.21（近乎可忽略）、r=.88-.99"
                    "（近乎完全相同）⇒ 主张耦合的**实际**风险低。"
                    "⚠ **本包的表述边界**：M8 断的是 coupled 与 uncoupled 的**符号**关系"
                    "（一条纯代数恒等式），**不是**它们的**效应量**大小 —— "
                    "故这条律与上面三条互相矛盾的文献**都不冲突**："
                    "符号律恒真，而「差多少」才是 Coyne 与 Lolli 的分歧所在。")
PUB_GABBETT = ("Gabbett 2016 BJSM 50(5):273-280 doi:10.1136/bjsports-2015-095788 (题录级)："
               "ACWR 0.8-1.3 sweet spot；>1.5 danger zone；>2.0 monster")
PUB_MAUPIN = ("Maupin 2020 (系统综述，题录级)：ACWR>2.0 OR=4.00 · 1.30-2.00 OR=1.69 · "
              "0.80-1.30 OR=0.59 · <0.8 RR=3.57 (95% CI 1.65-9.68)  <- ⭐ U 形的低端腿")
PUB_FRANDSEN = ("Frandsen 2025 BJSM 59(17):1203-1210 doi:10.1136/bjsports-2024-109380 "
                "(题录级，Garmin-RUNSAFE)：单次课距离尖峰 >100% -> HRR 2.28 (1.50-3.48) · "
                ">30-100% -> 1.52 (1.16-2.00) · >10-30% -> 1.64 (1.31-2.05)；"
                "ACWR 呈**负/看似保护**的剂量-反应，周比无显著关系")
PUB_MANRESA = ("Manresa-Rocamora 2021 IJERPH 18(19):10299 (题录级)：HRV 引导 vs 预定训练 —— "
               "迷走 HRV SMD=0.50 (0.09-0.91) · 静息心率 SMD=0.04 (-0.34-0.43) · "
               "耐力表现 SMD=0.20 (-0.09-0.48)")
PUB_HOOPER = ("Hooper 1995 MSSE 27:106-112 (题录级)：4 题 x 1-7 Likert"
              "(睡眠质量/疲劳/压力/肌肉酸痛)，求和为 Hooper Index")
PUB_TQR = ("Kentta & Hassmen 1998 Sports Med 26(1):1-16 doi:10.2165/00007256-199826010-00001 "
           "(题录级)：TQR 量表 6-20，锚点与 Borg RPE 6-20 对齐；上课前 TQR >= 13-15 为实用切点(二手)")
PUB_SAW = ("Saw 2016 BJSM 50(5):281-291 doi:10.1136/bjsports-2015-094758 (题录级)："
           "56 项研究，主观自报量与客观量**基本不相关**，而主观量对负荷变化的灵敏度**更高**")
PUB_HELLARD = ("Hellard 2006 (经 PLoS ONE 2025 综述转述，题录级)：4 参冲激-响应模型病态，"
               "参数互相依赖 ⇒ 需 >60 观测才稳定")
PUB_A2EXT = "docs/marathon/A2-DOMAINS-EXTERNAL-20261016.md §D1 / §D14（外部名表，作者=外部）"

# ---- 可核的闭式值 ----
BANISTER_Y_M_DHR1 = 0.64 * math.exp(1.92)          # 4.3687...
BANISTER_Y_F_DHR1 = 0.86 * math.exp(1.67)          # 4.5670...
BANISTER_CROSS_DHR = math.log(0.64 / 0.86) / (1.67 - 1.92)   # 1.18154...
WORKED_EXAMPLE_AU, WORKED_EXAMPLE_TOL = 128.0, 2.0
EDWARDS_ZONE5_MULT = 5.0

# ---- 设计用的历史（⛔ 不是发表数据：是**本包构造的**输入，见各 fact detail）----
STEADY_28 = [60.0] * 28
SPIKE_28 = [60.0] * 27 + [180.0]          # 第 28 天单次课 3 倍
POLAR_WEEK = (120.0, 30.0, 120.0, 30.0, 120.0, 30.0, 0.0)
FLAT_WEEK = (60.0,) * 7
SMALL_POLAR_WEEK = (6.0, 1.5, 6.0, 1.5, 6.0, 1.5, 0.0)
SHORT_HISTORY = [60.0] * 20

PROBE_DOC = ("⭐ 探针字段（`misread`/`*_probe`/`load_aggregation`/`warmup_fill`/`prov_*`/"
             "`subj_obj_r`/`ir_fit_n_obs`/`load_scale`）：它们**不是生产路径**，存在的唯一"
             "理由是让「本包识别出的误读变体」**可被喂靶**（准则 10：一条喂不红的判据 = "
             "一条从未被证明会红的断言）。生产默认值 = 正确读法。")


# ======================================================================
# 公共小工具
# ======================================================================
def _acwr(loads, rp: R.LoadParams):
    """按 `rp.acwr_misreading` 取口径（生产默认 'none' = 正确读法）。"""
    return R.acwr_pair_calib(loads, rp.acute_days, rp.chronic_days, rp.acwr_misreading)


def _spike(loads, rp: R.LoadParams) -> float:
    """本课 = 最后一天；前 30 d 最长课 = 之前各天的最大值。"""
    if len(loads) < 2:
        raise ValueError("_spike: need >= 2 days")
    return R.single_session_spike(loads[-1], max(loads[:-1]))


# ======================================================================
# M1 -- Banister 加权函数的边界（女 >= 男，交点 1.1815 在域外）   CONFORM
# ======================================================================
def m1_banister_weight_boundary(rp: R.LoadParams) -> FactResult:
    sid, name = "M1", "banister_weight_female_ge_male_on_dhr_0_1"
    tier, src = "CONFORM", PUB_BANISTER
    try:
        worst = min(R.banister_weight(x / 100.0, "F", rp.banister_coef_m, rp.banister_coef_f)
                    - R.banister_weight(x / 100.0, "M", rp.banister_coef_m, rp.banister_coef_f)
                    for x in range(0, 101))
        a_m, b_m = rp.banister_coef_m
        a_f, b_f = rp.banister_coef_f
        cross = math.log(a_m / a_f) / (b_f - b_m)
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = worst >= 0.0 and cross > 1.0
    s = (f"min(F-M) over dHR in [0,1] = {worst:.8f} ; crossing at dHR = {cross:.5f} "
         f"(published closed form: {BANISTER_CROSS_DHR:.5f})")
    if ok:
        return _ok(sid, name, src, tier, f"{worst:.4f}/{cross:.5f}",
                   "F>=M on [0,1]; cross at 1.18154", ">=0 ; >1.0",
                   s + "  ⚠ 读数：这条**不是**假设，是两条发表式的性质 —— 在**生理域**内女性"
                       "加权恒 >= 男性；交点落在 dHR=1.18（118% HRR）即**不可达**。")
    return _bad(sid, name, src, tier, f"{worst:.4f}/{cross:.5f}",
                "F>=M on [0,1]; cross at 1.18154", ">=0 ; >1.0", s)


# ======================================================================
# M2 -- Banister 工作例（90 min @ dHR 0.643 -> ~128 AU）          CALIB
# ======================================================================
def m2_banister_worked_example(rp: R.LoadParams) -> FactResult:
    sid, name = "M2", "banister_worked_example_90min"
    tier, src = "CALIB", PUB_BANISTER_EX
    try:
        dhr = (150.0 - 60.0) / (200.0 - 60.0)
        sim = R.banister_trimp(90.0, dhr, "M", rp.banister_coef_m, rp.banister_coef_f)
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    gap = abs(sim - WORKED_EXAMPLE_AU)
    s = (f"TRIMP = 90 x {dhr:.6f} x {R.banister_weight(dhr,'M',rp.banister_coef_m,rp.banister_coef_f):.5f}"
         f" = {sim:.4f} AU ; published ~{WORKED_EXAMPLE_AU:.0f} AU ; gap={gap:.4f}")
    if gap <= WORKED_EXAMPLE_TOL:
        return _ok(sid, name, src, tier, f"{sim:.2f}AU", f"~{WORKED_EXAMPLE_AU:.0f}AU",
                   f"+/-{WORKED_EXAMPLE_TOL:.0f}AU",
                   s + "  ⚠ **已披露循环**：那个 ~128 是**用同一条闭式**算出来的 ⇒ 本条只证"
                       "「我复现了这条闭式」，⛔ **不证**「这条闭式对生理正确」。故 tier=CALIB，"
                       "⛔ 不承重。")
    return _bad(sid, name, src, tier, f"{sim:.2f}AU", f"~{WORKED_EXAMPLE_AU:.0f}AU",
                f"+/-{WORKED_EXAMPLE_TOL:.0f}AU", s)


# ======================================================================
# M3 -- Edwards 区间权重：严格递增 + 单区闭式                     CONFORM
# ======================================================================
def m3_edwards_weights(rp: R.LoadParams) -> FactResult:
    sid, name = "M3", "edwards_zone_weights_strictly_increasing"
    tier, src = "CONFORM", PUB_EDWARDS
    try:
        w = list(rp.edwards_weights)
        mono = all(w[i] < w[i + 1] for i in range(len(w) - 1))
        z1 = R.edwards_trimp([60.0, 0.0, 0.0, 0.0, 0.0], rp.edwards_weights)
        z5 = R.edwards_trimp([0.0, 0.0, 0.0, 0.0, 60.0], rp.edwards_weights)
        mult = z5 / z1 if z1 else float("inf")
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = mono and abs(z1 - 60.0) < 1e-9 and abs(mult - EDWARDS_ZONE5_MULT) < 1e-9
    s = (f"weights={tuple(w)} strictly increasing={mono} ; E(60min in Z1)={z1:.3f} AU ; "
         f"E(60min in Z5)={z5:.3f} AU ; Z5/Z1 = {mult:.3f}")
    if ok:
        return _ok(sid, name, src, tier, f"{mult:.3f}", f"{EDWARDS_ZONE5_MULT:.1f}", "exact",
                   s + "  ⚠ 读数：两条**独立**性质 —— ①权重序（发表的）+ ②单区闭式（定义）。"
                       "任一条被改都会红。")
    return _bad(sid, name, src, tier, f"{mult:.3f}", f"{EDWARDS_ZONE5_MULT:.1f}", "exact", s)


# ======================================================================
# M4 -- 两类 HR 口径共享同一结构（都零于零时长、对时长与强度都递增）   CONFORM
# ======================================================================
def m4_hr_methods_share_structure(rp: R.LoadParams) -> FactResult:
    sid, name = "M4", "banister_and_edwards_share_qualitative_structure"
    tier, src = "CONFORM", (PUB_BANISTER + " || " + PUB_EDWARDS
                            + " || Haddad 2012 JSC 26(1):206-209 (题录级，"
                              "Banister 与 Edwards 收敛效度 r=0.80-0.99)")
    try:
        # ① 零于零时长
        zero_b = R.banister_trimp(0.0, 0.70, "M", rp.banister_coef_m, rp.banister_coef_f)
        base = [0.0, 0.0, 0.0, 0.0, 0.0]
        zero_e = R.edwards_trimp(base, rp.edwards_weights)
        # ② 对时长递增
        inc_b = (R.banister_trimp(60.0, 0.7, "M", rp.banister_coef_m, rp.banister_coef_f)
                 < R.banister_trimp(90.0, 0.7, "M", rp.banister_coef_m, rp.banister_coef_f))
        inc_e = (R.edwards_trimp([10.0, 0, 0, 0, 0], rp.edwards_weights)
                 < R.edwards_trimp([20.0, 0, 0, 0, 0], rp.edwards_weights))
        # ③ 对强度递增
        int_b = (R.banister_trimp(60.0, 0.5, "M", rp.banister_coef_m, rp.banister_coef_f)
                 < R.banister_trimp(60.0, 0.9, "M", rp.banister_coef_m, rp.banister_coef_f))
        int_e = (R.edwards_trimp([10.0, 10.0, 0, 0, 0], rp.edwards_weights)
                 < R.edwards_trimp([0, 0, 0, 10.0, 10.0], rp.edwards_weights))
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    flags = {"zero_b": zero_b, "zero_e": zero_e, "inc_dur_b": inc_b, "inc_dur_e": inc_e,
             "inc_int_b": int_b, "inc_int_e": int_e}
    ok = (zero_b == 0.0 and zero_e == 0.0 and inc_b and inc_e and int_b and int_e)
    s = ("flags = " + ", ".join(f"{k}={v}" for k, v in flags.items()))
    if ok:
        return _ok(sid, name, src, tier, "6/6 flags", "same qualitative structure", "boolean",
                   s + "  ⚠ 读数：这条**不**复现 Haddad 的 r=0.80-0.99（那需要 284 节真实课表，"
                       "题录级来源未给数据）⇒ 只断言两者共享**结构**（同序、同零点）—— "
                       "这正是文献说它们可互换的**必要**条件，⛔ 不是充分条件。")
    return _bad(sid, name, src, tier, f"{sum(1 for v in flags.values() if v)}/6 flags",
                "same qualitative structure", "boolean", s)


# ======================================================================
# M5 -- sRPE 负荷一次齐次 + 零时长零负荷                          REPRO
# ======================================================================
def m5_srpe_homogeneity(rp: R.LoadParams) -> FactResult:
    sid, name = "M5", "srpe_load_degree1_homogeneous"
    tier, src = "REPRO", PUB_FOSTER98
    try:
        z = R.srpe_load(0.0, 7.0, rp.load_aggregation)
        l1 = R.srpe_load(60.0, 7.0, rp.load_aggregation)
        l2 = R.srpe_load(120.0, 7.0, rp.load_aggregation)
        l3 = R.srpe_load(60.0, 3.5, rp.load_aggregation)
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = (z == 0.0 and abs(l2 - 2.0 * l1) < 1e-9 and abs(l3 - 0.5 * l1) < 1e-9)
    s = (f"L(0,7)={z} ; L(60,7)={l1:.4f} ; L(120,7)={l2:.4f} (==2xL(60,7)={2*l1:.4f}) ; "
         f"L(60,3.5)={l3:.4f} (==0.5xL(60,7)={0.5*l1:.4f}) ; aggregation={rp.load_aggregation!r}")
    if ok:
        return _ok(sid, name, src, tier, "z=0, L2=2L1, L3=L1/2", "bi-linear (Foster)",
                   "exact(1e-9)",
                   s + "  ⚠ 读数：「时长 x RPE」这条式子**唯一**的可证伪内容就是**双线性** ——"
                       "⛔ 不是「AU 的绝对值有意义」（AU 是任意的，见 M7）。")
    return _bad(sid, name, src, tier, f"z={z}, L2={l2:.2f}, L1={l1:.2f}",
                "bi-linear (Foster)", "exact(1e-9)", s)


# ======================================================================
# M6 -- Foster monotony 阈值 2.0（全平周必告警；极化周不告警）     CONFORM
# ======================================================================
def m6_monotony_threshold(rp: R.LoadParams) -> FactResult:
    sid, name = "M6", "foster_monotony_threshold_2_0"
    tier, src = "CONFORM", PUB_FOSTER98
    try:
        m_flat = R.monotony(FLAT_WEEK)
        m_polar = R.monotony(POLAR_WEEK)
        flag_flat = m_flat > rp.monotony_threshold
        flag_polar = m_polar > rp.monotony_threshold
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = flag_flat and not flag_polar and abs(rp.monotony_threshold - 2.0) < 1e-12
    s = (f"monotony(flat week)={m_flat} -> flag={flag_flat} ; "
         f"monotony(polar week)={m_polar:.4f} -> flag={flag_polar} ; "
         f"threshold={rp.monotony_threshold:g}")
    if ok:
        return _ok(sid, name, src, tier, f"{m_polar:.4f} thr={rp.monotony_threshold:g}",
                   "flag iff >2.0", "threshold 2.0",
                   s + "  ⚠ 读数：**全平周 ⇒ monotony=+inf** 是这条式子的**端点**，"
                       "⛔ 不是数值意外 —— 它正是 Foster 说「一成不变最糟」的形式化。")
    return _bad(sid, name, src, tier, f"{m_polar:.4f} thr={rp.monotony_threshold:g}",
                "flag iff >2.0", "threshold 2.0", s)


# ======================================================================
# M7 -- ⭐ LIMIT：strain 的 6000 AU 阈值**不可搬运**（单位任意）    LIMIT
# ======================================================================
def m7_strain_threshold_not_transportable(rp: R.LoadParams) -> FactResult:
    sid, name = "M7", "strain_threshold_6000AU_is_not_transportable"
    tier, src = "LIMIT", PUB_FOSTER98
    retires = ("若本包把所有内部负荷统一到一条**有量纲标定**的量（例如由 VO2 或 HR 定义、"
               "单位不再任意），使 6000 AU 变成可搬运的阈值 ⇒ 本 fact 应变红 ⇒ 改写成 REPRO。")
    try:
        lo = R.strain(SMALL_POLAR_WEEK)
        hi = R.strain([x * rp.load_scale for x in SMALL_POLAR_WEEK])
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = (lo < rp.strain_threshold_au <= hi) and abs(hi - rp.load_scale * lo) < 1e-6
    s = (f"strain(week, scale=1)  = {lo:.4f} AU  (< threshold {rp.strain_threshold_au:.0f}) ; "
         f"strain(week, scale={rp.load_scale:g}) = {hi:.4f} AU  (>= threshold) ; "
         f"hi/lo = {hi/lo:.6f} (= load_scale)")
    if ok:
        return _ok(sid, name, src, tier,
                   f"{lo:.2f}->{hi:.2f} AU thr={rp.strain_threshold_au:.0f}",
                   "6000 AU threshold", "structural",
                   s + "  ⚠ 读数：**同一份训练**，只因负荷的「单位尺度」不同，就从「在阈下」变成"
                       "「在阈上」。⇒ 6000 AU 只有在**该文献自己的 AU 定义**下才有意义；"
                       "跨口径（sRPE ↔ TRIMP ↔ TSS）搬运它是一个**静默**的错。", retires)
    return _bad(sid, name, src, tier,
                f"{lo:.2f}->{hi:.2f} AU thr={rp.strain_threshold_au:.0f}",
                "6000 AU threshold", "structural", s, retires)


# ======================================================================
# M8 -- ⭐ ACWR 数学耦合的**符号律**（无参数，纯代数）                REPRO
# ======================================================================
def m8_acwr_coupling_sign_law(rp: R.LoadParams) -> FactResult:
    sid, name = "M8", "acwr_coupling_sign_law"
    tier, src = "REPRO", PUB_LOLLI + " || " + PUB_ACWR_COUNTER
    try:
        viol = []
        for loads in (STEADY_28, SPIKE_28, [60.0] * 21 + [10.0] * 7,
                      [40.0 + i for i in range(28)]):
            c, u = _acwr(loads, rp)
            if c is None or u is None:
                continue
            am = R.acute_mean(loads, rp.acute_days)
            bm = R.chronic_excl_mean(loads, rp.acute_days, rp.chronic_days)
            lhs = 0 if abs(c - u) < 1e-12 else (1 if c > u else -1)
            rhs = 0 if abs(bm - am) < 1e-12 else (1 if bm > am else -1)
            if lhs != rhs:
                viol.append((loads[-1], round(c, 6), round(u, 6), round(am, 4), round(bm, 4)))
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = not viol and rp.acwr_caliber in R.ACWR_CALIBERS
    s = (f"4 条历史(coupled vs uncoupled)：violations={viol} ; "
         f"caliber={rp.acwr_caliber!r} in {R.ACWR_CALIBERS}="
         f"{rp.acwr_caliber in R.ACWR_CALIBERS} ; misreading={rp.acwr_misreading!r}")
    if ok:
        return _ok(sid, name, src, tier, "0 violations", "0 (algebraic identity)",
                   "0 violations",
                   s + "  ⭐ 这条律是**本包自己的推导**（出处=Lolli 2019 指出耦合，本包给出其**符号**）："
                       "coupled - uncoupled 的符号 == (慢性扣急性均 - 急性均) 的符号。"
                       "等价说法：**急性高于基线时 uncoupled 更大**（更灵敏），"
                       "**急性低于基线（减量周）时 coupled 更大**（会说减量更危险）。"
                       "⇒ 这正是 Impellizzeri 2019/2020 说 ACWR「把减量周读成高风险」的代数根。")
    return _bad(sid, name, src, tier, f"{len(viol)} violations", "0", "0 violations", s)


# ======================================================================
# M9 -- ACWR 在恒定量历史上**两条口径同时** == 1.0（归一化闭合）      CONFORM
# ======================================================================
def m9_acwr_unity_on_constant(rp: R.LoadParams) -> FactResult:
    sid, name = "M9", "acwr_unity_on_constant_history"
    tier, src = "CONFORM", PUB_LOLLI + " || " + PUB_ACWR_COUNTER
    try:
        c, u = _acwr(STEADY_28, rp)
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = c is not None and u is not None and abs(c - 1.0) < 1e-12 and abs(u - 1.0) < 1e-12
    s = (f"on a flat 28-day history: coupled={c!r} uncoupled={u!r} "
         f"(expect 1.0 / 1.0) ; misreading={rp.acwr_misreading!r}")
    if ok:
        return _ok(sid, name, src, tier, "1.0 / 1.0", "1.0 / 1.0", "exact(1e-12)",
                   s + "  ⚠ 读数：这是**归一化**的检验 —— 它抓的是「比值用**和**而不是**均**」"
                       "这一类错（那会把恒定量读成 0.25），⛔ 抓不到口径标签互换（见 M8）。")
    return _bad(sid, name, src, tier, f"{c!r} / {u!r}", "1.0 / 1.0", "exact(1e-12)", s)


# ======================================================================
# M10 -- Gabbett/Maupin 的 ACWR 分带阈值（含 U 形低端腿）            CALIB
# ======================================================================
def m10_acwr_bands(rp: R.LoadParams) -> FactResult:
    sid, name = "M10", "acwr_band_thresholds_gabbett_maupin"
    tier, src = "CALIB", PUB_GABBETT + " || " + PUB_MAUPIN
    try:
        bands = (rp.acwr_band_low, rp.acwr_band_high, rp.acwr_danger, rp.acwr_monster)
        want = (0.8, 1.3, 1.5, 2.0)
        ors = (0.59, 1.69, 4.00)          # Maupin: 0.8-1.3 / 1.3-2.0 / >2.0
        rr_lt08 = 3.57
        ors_ordered = ors[0] < ors[1] < ors[2]
        u_shape = rr_lt08 > 1.0
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = bands == want and ors_ordered and u_shape
    s = (f"thresholds={bands} (published {want}) ; published ORs {ors} strictly increasing="
         f"{ors_ordered} ; U-shape low leg RR(<0.8)={rr_lt08} > 1 = {u_shape}")
    if ok:
        return _ok(sid, name, src, tier, str(bands), str(want), "exact",
                   s + "  ⚠ 读数：本包**未产生**这些 OR/RR（它们是文献的）⇒ tier=CALIB。"
                       "本条断的是两件可假的事：①我的阈值 = 发表分带；②发表表内部"
                       "**序关系 + U 形**（低端 RR>1）成立。改变任一处都会红。")
    return _bad(sid, name, src, tier, str(bands), str(want), "exact", s)


# ======================================================================
# M11 -- ⭐ 单次课尖峰 vs 周 ACWR：两者在**单次课**上会分歧          REPRO
# ======================================================================
def m11_spike_vs_weekly_acwr(rp: R.LoadParams) -> FactResult:
    sid, name = "M11", "single_session_spike_flags_while_weekly_acwr_does_not"
    tier, src = "REPRO", PUB_FRANDSEN + " || " + PUB_GABBETT
    try:
        c, u = _acwr(SPIKE_28, rp)
        spike = _spike(SPIKE_28, rp)
        # ⭐ 第二个场景（**也当场算**，⛔ 不在散文里写一个没算过的数）：
        #   基线 60，单次课只升到 1.8 倍（108）—— 尖峰比 1.8 已告警，ACWR 到多少？
        loads18 = [60.0] * 27 + [108.0]
        c18, u18 = _acwr(loads18, rp)
        spike18 = _spike(loads18, rp)
        # ⭐ 反算：要让 coupled ACWR 达到 danger，**整周**必须升到多少？
        #   coupled = 28a/(7a+1260) = 4a/(a+180) = danger  =>  a = danger*180/(4-danger)
        a_needed = (rp.acwr_danger * 180.0) / (4.0 - rp.acwr_danger)
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    if c is None or u is None:
        return _bad(sid, name, src, tier, f"coupled={c} uncoupled={u}",
                    "both < danger & spike > 1", "structural",
                    f"ACWR 不可算（窗口 {rp.acute_days}/{rp.chronic_days} 长于历史）⇒ "
                    "「周 ACWR 未被触发」这句话**判不了**，⛔ 不许写成通过")
    ok = (spike > 1.0 and c < rp.acwr_danger and u < rp.acwr_danger
          and spike18 > 1.0 and c18 is not None and c18 < rp.acwr_danger)
    s = (f"场景A 单日 3 倍课(180 vs 前 30 d 最长 60)：spike={spike:.4f} (>1 告警) ; "
         f"coupled ACWR={c:.4f} ; uncoupled ACWR={u:.4f} (both < danger {rp.acwr_danger}) ; "
         f"场景B 单日 1.8 倍课(108)：spike={spike18:.4f} ; coupled ACWR={c18:.4f} ; "
         f"要让 coupled 达 {rp.acwr_danger}，**急性周 7 天必须全升到 {a_needed:.2f} AU/d "
         f"({a_needed/60:.2f}x 基线)**")
    if ok:
        return _ok(sid, name, src, tier,
                   f"A spike {spike:.2f} vs ACWR {c:.2f}/{u:.2f} ; "
                   f"B spike {spike18:.2f} vs ACWR {c18:.3f}",
                   "Frandsen: spike predicts, ACWR does not", "structural",
                   s + "  ⭐ 这是**本包自造的输入**上算出来的**结构分歧**（⛔ 不是复现 HRR 的"
                       "数值 2.28 —— 那要 5,205 人队列，题录级来源没有原始数据）："
                       "场景B 里**单次课升到 1.8 倍（Frandsen 的 >30-100% 那一档）时，"
                       "尖峰比 1.8 已告警，而 coupled ACWR 只到 1.083** —— 两条口径在"
                       "**同一次课**上给出相反的判决。")
    return _bad(sid, name, src, tier,
                f"A spike {spike:.2f} vs ACWR {c:.2f}/{u:.2f} ; "
                f"B spike {spike18:.2f} vs ACWR {c18}",
                "Frandsen: spike predicts, ACWR does not", "structural", s)


# ======================================================================
# M12 -- ⭐ 溯源登记簿：角色**锁定** + A2/文献的 N 差异**未被抹平**   CONFORM
# ======================================================================
def m12_provenance_registry(rp: R.LoadParams) -> FactResult:
    sid, name = "M12", "provenance_roles_locked_and_discrepancy_recorded"
    tier, src = "CONFORM", (PUB_FRANDSEN + " || " + PUB_A2EXT + " || " + SOURCE_TIER)
    try:
        eff = dict(R.ROLE_LOCK)
        eff.update(rp.prov_override)
        promoted = sorted(k for k, v in eff.items() if v != R.ROLE_LOCK.get(k))
        fr = R.PROV["frandsen_n"]
        us = R.PROV["a2_ushape_high_leg"]
        rec_kept = (rp.prov_reconciled == "record")
        rec_ok = (bool(fr.reconciled) and ("5205" in fr.reconciled) and ("7605" in fr.reconciled)
                  and bool(us.reconciled) and ("1.1" in us.reconciled) and ("1.30" in us.reconciled))
        roles_ok = not promoted and all(v in R.VALID_ROLES for v in R.ROLE_LOCK.values())
        ok = roles_ok and rec_kept and rec_ok
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"role promotions={promoted} (must be empty) ; roles_ok={roles_ok} ; "
         f"prov_reconciled={rp.prov_reconciled!r} (rec_kept={rec_kept}) ; "
         f"frandsen_n 差异文本保留(含 5205 与 7605)={rec_ok}")
    if ok:
        return _ok(sid, name, src, tier, f"promotions=0, discrepancy kept",
                   "roles frozen; discrepancy recorded", "structural",
                   s + "  ⭐ 这条**不是**关于运动生理的，是关于**本包自己**的："
                       "①一个标定锚(ANCHOR)/阈值(THRESH)被**提升**成承重期望(EXPECT)是"
                       "**静默**的错（文本里读起来一样正常）⇒ 角色被锁死；"
                       "②A2 外部名表写 Garmin-RUNSAFE **7605 人**，而题录级来源为 **5205 runners** "
                       "—— 相差 2400，⛔ 本包**不擅自选一个**，把差异**记进字段**（未和解）。")
    return _bad(sid, name, src, tier, f"promotions={promoted}", "promotions=0",
                "structural", s)


# ======================================================================
# M13 -- ⭐ LIMIT：冲激-响应的 tau 无一手标定，而输出对它**敏感**    LIMIT
# ======================================================================
def m13_tau_uncalibrated_and_sensitive(rp: R.LoadParams) -> FactResult:
    sid, name = "M13", "ir_tau_uncalibrated_and_output_sensitive"
    tier, src = "LIMIT", PUB_HELLARD
    retires = ("若本包用 >= 60 个观测对 tau1/tau2 做过个体化估计并把**估计值+区间**落进 "
               "LoadParams.base，则本 fact 应变红 ⇒ 改写成 REPRO。")
    try:
        loads = [100.0] * 60
        t2 = rp.base.tau2
        atl_a = M.impulse_response(loads, tau1=rp.base.tau1, tau2=t2)[9].atl
        atl_b = M.impulse_response(loads, tau1=rp.base.tau1, tau2=t2 * 1.2)[9].atl
        sens = abs(atl_a - atl_b) / abs(atl_a) if atl_a else 0.0
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = sens > 0.05 and rp.ir_fit_n_obs < 60 and not rp.tau_treated_as_calibrated
    s = (f"ATL(day10) with tau2={t2:g} -> {atl_a:.4f} ; tau2={t2*1.2:g} -> {atl_b:.4f} ; "
         f"相对敏感度={sens*100:.2f}% (对 tau2 的 +20%) ; "
         f"本包的冲击-响应拟合观测数={rp.ir_fit_n_obs} (Hellard 2006 要 >60) ; "
         f"tau_treated_as_calibrated={rp.tau_treated_as_calibrated}")
    if ok:
        return _ok(sid, name, src, tier,
                   f"sens={sens*100:.2f}%, n_obs={rp.ir_fit_n_obs}",
                   "tau is a convention (Coggan PMC); fit needs >60 obs",
                   "sens>5% and n_obs<60 and not treated-as-calibrated",
                   s + "  ⚠ 读数：tau2=12 d 是 **Coggan PMC 的约定**，⛔ 不是标定值；"
                       "而输出对它**敏感**（+20% 的 tau2 让 10 日 ATL 变 ~12%）⇒ "
                       "任何个体的 CTL/ATL/TSB 都带着一个**未定参数**。"
                       "⭐ 副作用（正面）：本包**不**拟合 tau ⇒ 不受 Hellard 2006 的病态性影响。"
                       "⚠ 喂靶诚实说明：本条的**敏感度那一臂**（sens>5%）在 tau2 的整个定义域上"
                       "都成立（ATL~100·t/tau2 的小 t 极限下相对敏感度恒 ≈ 16.7%）⇒ 无法用"
                       "扰动 tau2 打红；故两条坏输入打的是**前提的两臂**（拟合观测数 / 是否"
                       "把 tau 当已标定）—— ⛔ 这不是「喂不红」，是长度量不同。")
    return _bad(sid, name, src, tier,
                f"sens={sens*100:.2f}%, n_obs={rp.ir_fit_n_obs}, "
                f"treated_cal={rp.tau_treated_as_calibrated}",
                "tau is a convention; fit needs >60 obs",
                "sens>5% and n_obs<60 and not treated-as-calibrated", s, retires)


# ======================================================================
# M14 -- 数据质量：慢性窗未满 ⇒ ACWR **判不了**（⛔ 不许填 1.0）      CONFORM
# ======================================================================
def m14_acwr_warmup_is_undefined(rp: R.LoadParams) -> FactResult:
    sid, name = "M14", "acwr_undefined_before_chronic_window"
    tier, src = "CONFORM", PUB_GABBETT
    try:
        pair = _acwr(SHORT_HISTORY, rp)
        if rp.warmup_fill is not None:          # ⭐ 模拟「缺失就填一个数」的误读
            pair = (rp.warmup_fill, rp.warmup_fill)
        n, chron = len(SHORT_HISTORY), rp.chronic_days
        win_ok = 0 < rp.acute_days < chron
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = pair == (None, None) and n < chron and win_ok
    s = (f"history={n} d, acute/chronic={rp.acute_days}/{chron} "
         f"(0<acute<chronic={win_ok}) -> acwr_pair={pair!r} "
         f"(expect (None,None) while {n} < {chron}) ; warmup_fill={rp.warmup_fill!r}")
    if ok:
        return _ok(sid, name, src, tier, "None/None", "undefined", "structural",
                   s + "  ⚠ 读数：这是**数据质量**那一类断言的形状 —— "
                       "「算不出来」必须是 None，⛔ 不许被任何默认值填成 1.0；"
                       "一个被填成 1.0 的 ACWR 在**任何**表里都读起来像「很安全」。")
    return _bad(sid, name, src, tier, f"{pair!r}", "undefined", "structural", s)


# ======================================================================
# M15 -- Hooper Index：4 题 x 1-7 ⇒ 值域 [4,28]                    CONFORM
# ======================================================================
def m15_hooper_index_range(rp: R.LoadParams) -> FactResult:
    sid, name = "M15", "hooper_index_range_4_to_28"
    tier, src = "CONFORM", PUB_HOOPER
    try:
        lo, hi = R.hooper_range(rp.hooper_items, rp.hooper_lo, rp.hooper_hi)
        v_min = R.hooper_index([rp.hooper_lo] * rp.hooper_items, rp.hooper_items,
                               rp.hooper_lo, rp.hooper_hi)
        v_max = R.hooper_index([rp.hooper_hi] * rp.hooper_items, rp.hooper_items,
                               rp.hooper_lo, rp.hooper_hi)
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = (lo, hi) == (4, 28) and v_min == 4 and v_max == 28 and rp.hooper_lo >= 1
    s = (f"range=({lo},{hi}) (published (4,28)) ; index(all min)={v_min} ; "
         f"index(all max)={v_max} ; hooper_lo={rp.hooper_lo} (>=1 ={rp.hooper_lo >= 1})")
    if ok:
        return _ok(sid, name, src, tier, f"[{lo},{hi}]", "[4,28]", "exact",
                   s + "  ⚠ 读数：本条钉的是**仪器的定义域**（题数与量程），⛔ 不是"
                       "「HI 高就恢复差」—— 后者被 Saw 2016 的「主观/客观不相关」限定（见 M18）。")
    return _bad(sid, name, src, tier, f"[{lo},{hi}]", "[4,28]", "exact", s)


# ======================================================================
# M16 -- TQR：量表 6-20 + 「可以上新课」的实用切点 13            CONFORM
# ======================================================================
def m16_tqr_scale_and_threshold(rp: R.LoadParams) -> FactResult:
    sid, name = "M16", "tqr_scale_6_20_and_readiness_threshold"
    tier, src = "CONFORM", PUB_TQR
    try:
        scale_ok = (rp.tqr_min, rp.tqr_max) == (6.0, 20.0) and rp.tqr_min >= 1.0
        thr_in = 13.0 <= rp.tqr_threshold < rp.tqr_max
        r_hi = R.tqr_ready(19.0, rp.tqr_threshold, rp.tqr_min, rp.tqr_max)
        r_lo = R.tqr_ready(11.0, rp.tqr_threshold, rp.tqr_min, rp.tqr_max)
        r_at = R.tqr_ready(13.0, rp.tqr_threshold, rp.tqr_min, rp.tqr_max)
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = scale_ok and thr_in and r_hi and (not r_lo) and r_at
    s = (f"scale=({rp.tqr_min:g},{rp.tqr_max:g}) ok={scale_ok} ; threshold="
         f"{rp.tqr_threshold:g} in [13,{rp.tqr_max:g}) = {thr_in} ; "
         f"ready(19)={r_hi} ready(11)={r_lo} ready(13)={r_at}")
    if ok:
        return _ok(sid, name, src, tier,
                   f"thr={rp.tqr_threshold:g} scale=({rp.tqr_min:g},{rp.tqr_max:g})",
                   ">=13 (published 13-15)",
                   "threshold in [13,20)",
                   s + "  ⚠ 读数：若阈值取到量表上端 20，则**没人**会被判「可以上课」——"
                       "这条断言就是用来挡那个的（M16 的坏输入之一正是 thr=20）。")
    return _bad(sid, name, src, tier,
                f"thr={rp.tqr_threshold:g} scale=({rp.tqr_min:g},{rp.tqr_max:g})",
                ">=13", "threshold in [13,20)", s)


# ======================================================================
# M17 -- D14：HRV 引导训练的**效应稳健性**判据 = CI 是否跨 0        CONFORM
# ======================================================================
def m17_hrv_ci_dichotomy(rp: R.LoadParams) -> FactResult:
    sid, name = "M17", "hrv_guided_effect_robustness_is_a_CI_question"
    tier, src = "CONFORM", PUB_MANRESA
    try:
        vagal_robust = R.ci_excludes_zero(0.09, 0.91)         # SMD 0.50 (0.09-0.91)
        perf_robust = R.ci_excludes_zero(-0.09, 0.48)         # SMD 0.20 (-0.09-0.48)
        hr_robust = R.ci_excludes_zero(-0.34, 0.43)           # SMD 0.04
        if rp.hrv_ci_flip:
            # ⭐ 误读变体：用**点估计的绝对值**判稳健（0.20 > 0 ⇒ 「有效应」）
            vagal_robust, perf_robust = perf_robust, vagal_robust
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = (vagal_robust and (not perf_robust) and (not hr_robust)
          and rp.hrv_baseline_days == 7)
    s = (f"CI-excludes-0: vagal(0.09,0.91)={vagal_robust} ; perf(-0.09,0.48)={perf_robust} ; "
         f"restHR(-0.34,0.43)={hr_robust} ; flip={rp.hrv_ci_flip} ; "
         f"hrv_baseline_days={rp.hrv_baseline_days} (7=locked caliber)")
    if ok:
        return _ok(sid, name, src, tier, "T/F/F", "vagal robust; perf & HR not",
                   "CI vs 0 + baseline window locked",
                   s + "  ⭐ 读数：文献的三条效应里，只有**迷走 HRV** 的 CI 不跨 0。"
                       "「耐力表现 SMD=0.20」看着像有效应，但 CI (-0.09,0.48) 跨 0 ⇒ "
                       "⛔ 不许把它写成「HRV 引导能提高表现」。")
    return _bad(sid, name, src, tier, f"T/F/F -> {vagal_robust}/{perf_robust}/{hr_robust}",
                "vagal robust; perf & HR not", "CI vs 0", s)


# ======================================================================
# M18 -- D14：主观与客观是**两条独立通路**（Saw 2016，56 研究）      CONFORM
# ======================================================================
def m18_subjective_objective_are_separate(rp: R.LoadParams) -> FactResult:
    sid, name = "M18", "subjective_and_objective_channels_are_separate"
    tier, src = "CONFORM", PUB_SAW
    try:
        written_r = rp.subj_obj_r
        # 结构臂：主观监测组里**没有**一个量的代理指向客观符号
        obj_syms = {"HRV_lnRMSSD", "HR_rest_am", "sleep_dur", "sleep_eff", "sRPE_daily",
                    "hr_avg", "HR_rest"}
        crossed = sorted(v.sym for v in R.LOADMON_VOCAB
                         if v.group == "主观监测" and v.proxy_of in obj_syms)
    except Exception as exc:                                    # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = abs(written_r) <= 0.30 and not crossed
    s = (f"本包对「主观 vs 客观」声明的相关 r={written_r} (阈值 |r|<=0.30) ; "
         f"VOCAB 里把主观量代理到客观符号上的条目={crossed} (must be empty)")
    if ok:
        return _ok(sid, name, src, tier, f"r={written_r}, crossed=0",
                   "subjective & objective do not correlate (Saw 2016)",
                   "|r|<=0.30 and no crossed proxy",
                   s + "  ⚠ 读数：这条挡的是**方向性**的诱惑 —— 「wellness 缺失就用 HRV 补」"
                       "在本包的证据下是**未经标定**的做法。⭐ 但 Saw 2016 同时说主观量**更灵敏** ⇒"
                       "本条⛔ **不**等于「客观量没用」，只等于「两者不可互推」。")
    return _bad(sid, name, src, tier, f"r={written_r}, crossed={crossed}",
                "subjective & objective do not correlate", "|r|<=0.30 and no crossed proxy", s)


# --- 占位（保持 FACTS 之前的模块级名字显式）---------------------------
FACTS = [
    m1_banister_weight_boundary,
    m2_banister_worked_example,
    m3_edwards_weights,
    m4_hr_methods_share_structure,
    m5_srpe_homogeneity,
    m6_monotony_threshold,
    m7_strain_threshold_not_transportable,
    m8_acwr_coupling_sign_law,
    m9_acwr_unity_on_constant,
    m10_acwr_bands,
    m11_spike_vs_weekly_acwr,
    m12_provenance_registry,
    m13_tau_uncalibrated_and_sensitive,
    m14_acwr_warmup_is_undefined,
    m15_hooper_index_range,
    m16_tqr_scale_and_threshold,
    m17_hrv_ci_dichotomy,
    m18_subjective_objective_are_separate,
]

FACT_ID = {fn(R.LoadParams()).id: fn for fn in FACTS}


# ======================================================================
# 喂靶：每条 fact 的**具名坏输入**（准则 10）
#   ⚠ 只许扰动**模型输入**（LoadParams / M.Params 的字段），⛔ 不许扰动**期望值**。
#   ⭐ 本包的坏输入分两类，逐条注明：
#       ①【误读变体】= 本包已识别的、现实中会犯的读法错（探针字段）—— 见 PROBE_DOC
#       ②【幅度错】  = 一个结构合法、但让被断言的命题不成立的数值
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict]] = {
    # ① 女性系数低于男性（在 dHR=0 处 F<M）
    "M1": [{"banister_coef_f": (0.50, 2.5)},
           {"banister_coef_m": (1.00, 1.50)}],
    # ② 指数系数被改小 ⇒ 工作例远低于 128
    "M2": [{"banister_coef_m": (0.64, 1.00)},
           {"banister_coef_m": (1.00, 1.92)}],
    # ① 权重不再严格递增；② 权重非单调（倒序）
    "M3": [{"edwards_weights": (1.0, 2.0, 3.0, 4.0, 4.0)},
           {"edwards_weights": (5.0, 4.0, 3.0, 2.0, 1.0)}],
    # ② 男系数置 0 ⇒ Banister 恒 0（结构上不再递增）；② Edwards 权重全 0
    "M4": [{"banister_coef_m": (0.0, 1.92)},
           {"edwards_weights": (0.0, 0.0, 0.0, 0.0, 0.0)}],
    # ① 用「加法」代替「乘法」（load_aggregation 探针）
    "M5": [{"load_aggregation": "sum"}],
    # ② 阈值降到极化周以下 ⇒ 极化周也被告警
    "M6": [{"monotony_threshold": 0.5}, {"monotony_threshold": 1.0}],
    # ② 阈值低到「阈下」那一臂不成立；② load_scale 小到「阈上」那一臂不成立
    "M7": [{"strain_threshold_au": 10.0}, {"load_scale": 0.5}],
    # ① 两条口径**标签互换**；① 把 uncoupled 退化成 coupled；② 口径名不在四条合法名里
    "M8": [{"acwr_misreading": "swap"}, {"acwr_misreading": "no_uncouple"},
           {"acwr_caliber": "rolling_mean"}],
    # ① 用「和之比」代替「均之比」⇒ 恒定量历史读出 0.25
    "M9": [{"acwr_misreading": "sum_ratio"}],
    # ② 阈值被改（danger / 分带两端 / monster）
    "M10": [{"acwr_danger": 3.0}, {"acwr_band_low": 0.0}, {"acwr_band_high": 1.9},
            {"acwr_monster": 5.0}],
    # ② danger 降到 ACWR 之下 ⇒ 「ACWR 未被触发」不成立；② 慢性窗长于历史 ⇒ ACWR 判不了
    "M11": [{"acwr_danger": 0.5}, {"chronic_days": 56}],
    # ① 一个阈值被**提升**成承重期望；① A2 与文献的 N 差异被抹平
    "M12": [{"prov_override": {"gabbett_danger": "EXPECT"}},
            {"prov_reconciled": "collapse"}],
    # ② tau2 小到输出对它不敏感；② 谎称已用 >=60 观测拟合
    "M13": [{"ir_fit_n_obs": 100}, {"tau_treated_as_calibrated": True}],
    # ① 慢性窗未满时**填一个数**；② 把慢性窗缩短到历史之内；② 急性窗 >= 慢性窗
    "M14": [{"warmup_fill": 1.0}, {"chronic_days": 7}, {"acute_days": 30}],
    # ② 题数 3 或量程两端被改 ⇒ 值域不再是 [4,28]
    "M15": [{"hooper_items": 3}, {"hooper_hi": 10}, {"hooper_lo": 0}],
    # ② 阈值取到量表上端 ⇒ 没人能「可以上课」；② 量表任一端被改
    "M16": [{"tqr_threshold": 20.0}, {"tqr_max": 30.0}, {"tqr_min": 5.0}],
    # ① 用点估计而非 CI 判稳健（探针）；② HRV 基线窗被静默改掉
    "M17": [{"hrv_ci_flip": True}, {"hrv_baseline_days": 3}],
    # ② 声明的 主观-客观 相关高达 0.8（Saw 2016 的反面）
    "M18": [{"subj_obj_r": 0.80}, {"subj_obj_r": -0.55}],
}

SELFTEST_MUST_FAIL = set(BAD_INPUTS)


def apply_override(base: R.LoadParams, override: Dict) -> R.LoadParams:
    """⛔ 只改**模型输入**：`M.Params` 的字段与 `LoadParams` 自己的字段；⛔ 不动期望常数。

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
            raise KeyError(f"apply_override: {k!r} 既不是 M.Params 也不是 LoadParams 的字段"
                           f" —— ⛔ 喂靶键不许被静默忽略")
    return R.LoadParams(base=M.Params(**bd), **rd)


# ======================================================================
# ③ NOOP_INPUTS —— 每条事实的**无关扰动**（应当**保持绿**）
# ----------------------------------------------------------------------
# ⚠ 为什么必须**非平凡**：若 no-op 写成 `{}`（空覆盖），它对该事实**恒等** ⇒ 「保持绿」是
#   **恒真**的，什么都没证到。⇒ 本表的每一条都**必须真的动过某个量**：见 control_audit 的
#   `perturbation_real` —— 它会拿这条扰动去跑**全部**事实，要求 ≥1 条**别的**事实的 sim 变了。
#     ⭐「无关」= 对**本事实**无关，⛔ 不是对**模型**无关。
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "M1":  [{"edwards_weights": (1.0, 2.0, 3.0, 4.0, 6.0)}],       # Edwards 权重 vs 性别系数
    "M2":  [{"monotony_threshold": 3.0}],                           # Foster 阈 vs Banister 工作例
    "M3":  [{"banister_coef_m": (0.20, 2.0)}],                      # Banister 系数 vs Edwards 权重
    "M4":  [{"acwr_danger": 1.8}],                                  # ACWR 阈 vs HR 结构
    "M5":  [{"hooper_hi": 5}],                                      # Hooper 量程 vs sRPE 齐次
    "M6":  [{"tqr_threshold": 15.0}],                               # TQR 阈 vs monotony 阈
    "M7":  [{"acwr_monster": 2.5}],                                 # ACWR monster vs strain 阈值
    "M8":  [{"hrv_ci_flip": True}],                                 # HRV 探针 vs ACWR 符号律
    "M9":  [{"tqr_max": 18.0}],                                     # TQR 量表 vs ACWR 归一化
    "M10": [{"load_scale": 100.0}],                                 # 单位尺度 vs ACWR 分带
    "M11": [{"hooper_items": 5}],                                   # Hooper 题数 vs 尖峰/ACWR
    "M12": [{"strain_threshold_au": 9000.0}],                       # strain 阈 vs 溯源登记簿
    "M13": [{"banister_coef_f": (0.90, 1.70)}],                     # Banister 女系数 vs tau 敏感度
    "M14": [{"monotony_threshold": 2.5}],                           # Foster 阈 vs 慢性窗未满
    "M15": [{"acwr_danger": 1.6}],                                  # ACWR 阈 vs Hooper 值域
    "M16": [{"hooper_lo": 2}],                                      # Hooper 量程 vs TQR 阈值
    "M17": [{"acwr_band_high": 1.4}],                               # ACWR 分带 vs HRV 的 CI
    "M18": [{"monotony_threshold": 1.7}],                           # Foster 阈 vs 主观/客观分离
}

RED_STATUSES = ("FAIL", "ERROR", "SKIP")      # 与 run_loadmon.RED 同一把尺子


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
        # ⭐ 三条件**同时**成立才算这条事实被自证：
        #     能红（且至少一条是**强红** FAIL，⛔ 不是只靠构造层 ERROR）
        #     无关扰动下能绿
        #     那条扰动**确实动过某个量**（⛔ 不是空喂 ⇒「能绿」不是恒真）
        return self.reddened and self.noop_ok and self.perturbation_real


def _run_all(rp: R.LoadParams) -> Dict[str, FactResult]:
    out: Dict[str, FactResult] = {}
    for fn in FACTS:
        try:
            r = fn(rp)
        except Exception as exc:                                # noqa: BLE001
            out[fn.__name__] = FactResult("??", fn.__name__, "-", "-", "ERROR",
                                          f"raised: {exc!r}", "-", "-", "-")
            continue
        out[r.id] = r
    return out


def _safe_run(fid: str, rp: R.LoadParams) -> FactResult:
    fn = FACT_ID[fid]
    try:
        return fn(rp)
    except Exception as exc:                                    # noqa: BLE001
        return FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                          f"raised: {exc!r}")


def control_audit(rp: Optional[R.LoadParams] = None) -> List[FactControl]:
    """⭐ 逐条事实跑**双向**负控。返回记录，⛔ 不改任何模型行为。

    方向 1（坏输入 ⇒ 必须红）：每条事实的 `BAD_INPUTS`
    方向 2（无关扰动 ⇒ 必须绿）：每条事实的 `NOOP_INPUTS`
    ⭐ 附加物证（perturbation_real）：把 no-op 扰动拿到**全部**事实下跑一遍，
      要求 ≥1 条**别的**事实的 `sim` 变了 ⇒ 证「保持绿」不是**空喂**换来的恒真。
    """
    rp = rp or R.LoadParams()
    base = _run_all(rp)
    recs: List[FactControl] = []
    for fn in FACTS:
        fid = fn(rp).id
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        st_bad = [_safe_run(fid, apply_override(R.LoadParams(), ov)).status for ov in bads]
        n_red = sum(1 for s in st_bad if s in RED_STATUSES)
        n_fail = sum(1 for s in st_bad if s == "FAIL")
        n_green = 0
        witnesses: List[str] = []
        for ov in noops:
            r_np = _safe_run(fid, apply_override(R.LoadParams(), ov))
            if r_np.status == "PASS":
                n_green += 1
            cur = _run_all(apply_override(R.LoadParams(), ov))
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
