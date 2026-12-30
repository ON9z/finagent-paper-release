"""
facts_race_tactics.py -- 比赛 / 战术 / 配速（D11）的**可证伪断言**。

每条 fact 是 `check(rp: RaceParams) -> FactResult`，形如
    assert_fact(name, source, simulated, published, tolerance)

状态语义（与 A3 的 `sim/facts.py`、`ext/recovery`、`ext/psychology` **逐字一致**）
    PASS  : |sim - published| 在容差内（数值一律**双向**夹逼）
    FAIL  : 超出容差
    SKIP  : 已知前提不满足（绝不静默变成 PASS）
    ERROR : 依赖不可用 / 抛异常（绝不静默变成 PASS）
SKIP 与 ERROR 都会让整轮非绿。见 run_race_tactics.py。

出处分级（与 ext/psychology 同一把尺子）
    REPRO  : 本模型输出与**独立**发表的定量关系吻合（无拟合参数）
    CONFORM: 模型遵守一条发表参数/阈值/结构（不等于"复现"）
    CALIB  : 发表值只是**标定锚**（已披露 => 该条不承重）
    PRED   : 本模型作出的**可测预测**（没有文献值，不许伪装成文献值）
    LIMIT  : 本模型的一条**已量化的限制** —— 断言的是"限制确实存在、且幅度是这么多"。
             一旦有人补上缺失的机制，它**会变红**；detail 里逐字写着改写指令。

⚠ 本域与 D10（心理）在**同一个 A3 之上**，但对象不同：D10 动的是"人"，D11 动的是
  "**这场比赛的安排**"（配速/赛道/集团/补给/热身/流程/预测）。A2 `:335` 逐字把 `RACE`
  排除在 `SES_type` 之外（"比赛/模拟赛，⛔ 不是训练课型"）⇒ **这一层由本包接手**。
"""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import model_race_tactics as R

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
    # ---- 每条事实必须过的**双向负控**（只红不算自证：恒红的事实同样没有区分力）----
    bad_input_count: int = 0      # 喂了几条"应当变红"的输入
    reddened_count: int = 0       # 其中**真的**变红（非 PASS）的条数
    fail_count: int = 0           # 其中**强红**（status=FAIL，不是构造层 ERROR）的条数
    noop_count: int = 0           # 喂了几条"应当保持绿"的无关扰动
    noop_green_count: int = 0     # 其中真的保持 PASS 的条数
    reddened: bool = True         # 喂不红 => **必须写 False**（不许写成 PASS）
    noop_ok: bool = True
    perturbation_real: bool = True  # 那条 no-op **确实动过某个量**（否则 == 喂了空，恒真）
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
# 发表值常数（**不是**模型输入 —— 它们是**期望**，故不许出现在 RaceParams 里，
#   否则"喂靶"就会去扰动期望、变成假红。喂靶只许扰动**模型输入**。见 apply_override。）
# ----------------------------------------------------------------------
# 两条通路都逐字读过一手正文（与 ext/psychology 同一条纪律）：
#   通路 A = EuropePMC REST（`/search`，resultType=core，返回**摘要原文**）
#   通路 B = EuropePMC `fullTextXML`（`/<PMCID>/fullTextXML`，正文含表格）
#   ！ 两条通路都用同一条检索 API 时，它们**不是**独立通路 —— 凡只走过 A 的条目，
#     下面逐个标明 `[A-only]`，⛔ 不静默当作已二次复核（准则 08）。
# ======================================================================
PUB_PLOS2026 = "PLOS ONE 2026 doi:10.1371/journal.pone.0352808 (PMC13379030)"
PUB_PLOS2026_SRC = (
    PUB_PLOS2026 + " 逐字: 'Variable-pacing was associated with the highest incidence of "
    "\"hitting the wall\" (pace decline >20% in the final segment; 85.4%).' "
    "⚠ 该文是**观测关联**（Boston 2015-2017, N=78,912），⛔ 不给剂量-响应曲线；"
    "把关联读成因果正是本包要在 dose-response 的 sat_src 里标出来的那一步")
PUB_PLOS_EVEN, PUB_PLOS_MILD, PUB_PLOS_STRONG, PUB_PLOS_VAR = 0.479, 0.319, 0.122, 0.080
PUB_PLOS_EVEN_T, PUB_PLOS_STRONG_T = 217.0, 276.0        # 均值完赛时间（分钟）
PUB_PLOS_WALL_VAR = 0.854
PUB_PLOS_EVEN_SUB3, PUB_PLOS_EVEN_CASUAL = 0.820, 0.196
PUB_FRONTPHYS2025 = "Front Physiol 2025 doi:10.3389/fphys.2025.1639816 (PMC12307312) [A-only]"
PUB_FRONTPHYS2025_SRC = (
    PUB_FRONTPHYS2025 + " 逐字: 'while not universally applicable, negative splits represent "
    "a scientifically grounded pacing method'（同文把机制列为糖原节省/体温调节/降低心血管漂移）")
PUB_SMO2024 = "Sports Med Open 2024 doi:10.1186/s40798-024-00802-9 (PMC11772656)"
PUB_SMO2024_SRC = (
    PUB_SMO2024 + " 逐字: 'We developed a simple drafting and pacing strategy that Kipchoge "
    "could have used to run the 2022 Berlin marathon in a surprising 1 h, 59 min and 48 s' ; "
    "'Using a better drafting strategy and a positive splitting pacing strategy, Kenyan "
    "runner Eliud Kipchoge could have broken the sub 2 h barrier in both the 2018 and 2022 "
    "editions of Berlin Marathon.' ⚠ 同文的**建议方向**是正分割 —— 与本表 anchor 的"
    "『匀速最优』**不矛盾**：那是**给定跟跑与配速员约束下**的最优，⛔ 不是自由跑的最优")
PUB_JBIOMECH2021 = "J Biomech 2021 doi:10.1016/j.jbiomech.2021.110457 [A-only]"
PUB_JBIOMECH2021_SRC = (
    PUB_JBIOMECH2021 + " 逐字: 'Aerodynamic power fractions of the total energy expenditure are "
    "found to be in the range of 2.6%-8.5%' ; 'Improvements in running economy are up to 3.5% "
    "for the best formation, leading to velocity gains of 2.3%. This translates to 154 s "
    "(~2.6 min) saved over a marathon distance.' ; 'certain factors, such as runners on the "
    "sides, can have a detrimental effect on drag reduction'（15/18/21/36 km/h 四档 CFD）")
PUB_SBIOMECH2024 = "Sports Biomech 2024 doi:10.1080/14763141.2021.2006295 [A-only]"
PUB_SBIOMECH2024_SRC = (
    PUB_SBIOMECH2024 + " 逐字: 'Running second in a group of 5 runners would be the most "
    "effective drafting strategy, with a reduction of aerodynamic drag reaching 63.3%, "
    "corresponding to an improvement of 4.4% of the running economy.' ; 'a 63.3% reduction in "
    "the aerodynamic forces yields a 2.9% faster running speed (20.7 to 21.31 km/h) for an "
    "equal metabolic cost'（该文另报省 3 min 28 s）")
PUB_JBIOMECH_ECON, PUB_JBIOMECH_VEL, PUB_JBIOMECH_DRAG = 0.035, 0.023, 0.756
PUB_JBIOMECH_SAVE_S = 154.0
PUB_JBIOMECH_AERO_LO, PUB_JBIOMECH_AERO_HI = 0.026, 0.085
PUB_SB_ECON, PUB_SB_VEL, PUB_SB_DRAG, PUB_SB_SAVE_S = 0.044, 0.029, 0.633, 208.0
PUB_EJSS2025 = "Eur J Sport Sci 2025 doi:10.1002/ejsc.70055 (PMC12501108)"
PUB_EJSS2025_SRC = (
    PUB_EJSS2025 + " 逐字: 'actual CHO intake (31.7 +/- 23.5 g/hr) was lower than planned "
    "(38.0 +/- 27.3 g/hr; p < 0.001)'（60 名 Tier-2 运动员；马拉松跑者 25.9 -> 21.7 g/hr，"
    "骑行者 58.9 -> 49.1）; 'proportionally, the shortfall was similar (~16%-17%) in both groups'")
PUB_EJSS_MAR_TGT, PUB_EJSS_MAR_ACT = 25.9, 21.7
PUB_EJSS_CYC_TGT, PUB_EJSS_CYC_ACT = 58.9, 49.1
# ⚠ 口径（符号）：shorfall = (planned - actual) / planned ⇒ **正数**。
#   论文逐字写 "~16%-17%"，所以带宽取**论文那句话自己的中心** 16.5% ± 5 个百分点，
#   ⛔ 不是绕着本包的实测量定出来的。
PUB_EJSS_SHORT_LO, PUB_EJSS_SHORT_HI = 0.115, 0.215
PUB_JNUTR2026 = "J Nutr 2026 doi:10.1016/j.tjnut.2026.101442 (PMC13197957)"
PUB_JNUTR2026_SRC = (
    PUB_JNUTR2026 + " 逐字: 'the 2016 sport nutrition guidelines from the American College of "
    "Sports Medicine recommend CHO intakes <=90 g/h (from multiple-transportable CHOs, e.g., "
    "glucose/fructose mixtures), as targeted to exercise that is >2.5-3 h in duration' ; "
    "'contemporary research suggests that the upper limit of CHO intake could increase from 90 "
    "to 120 g/h (at least for trained participants)'")
PUB_JNUTR_CAP, PUB_JNUTR_ALT = 90.0, 120.0
PUB_SCIREP2026 = "Sci Rep 2026 doi:10.1038/s41598-026-56334-7 (PMC13328548)"
PUB_SCIREP2026_SRC = (
    PUB_SCIREP2026 + " 逐字（N=873,334, Berlin 1999-2025）：'hitting the wall'（末段减速 >=20%）"
    "男性 17.63% vs 女性 9.66%；crude OR 2.00 (95% CI 1.97-2.03)，adjusted OR 3.88 (3.81-3.94)")
PUB_SCIREP_WALL_M, PUB_SCIREP_WALL_F = 0.1763, 0.0966
PUB_SCIREP_OR_C, PUB_SCIREP_OR_A = 2.00, 3.88
PUB_MEDICINA2026 = "Medicina 2026 doi:10.3390/medicina62081503 (PMC13515297) [A-only]"
PUB_MEDICINA2026_SRC = (
    PUB_MEDICINA2026 + " 逐字（37 研究叙述性综述）: 'generally more even pacing in the "
    "half-marathon and more positive pacing in the marathon' ; 'Performance level showed the "
    "strongest association with pacing behavior: faster runners exhibited more stable pacing "
    "patterns'")
PUB_BMCSMR2016 = "BMC Sports Sci Med Rehabil 2016 doi:10.1186/s13102-016-0052-y (PMC5000509)"
PUB_BMCSMR2016_SRC = (
    PUB_BMCSMR2016 + " 逐字（N=2303）: 'The commonly used Riegel formula for race time "
    "prediction was well-calibrated for races up to a half-marathon, but dramatically "
    "underestimated marathon time, giving times at least 10 min too fast for half of runners.' ; "
    "'The mean squared error for Riegel was 381 compared to 228 (model based on one prior race) "
    "and 208 (model based on two prior races).'")
PUB_BMCSMR_MSE_RIEGEL, PUB_BMCSMR_MSE_1, PUB_BMCSMR_MSE_2 = 381.0, 228.0, 208.0
PUB_BMCSMR_MIN_BIAS = 10.0
PUB_SMIO2024 = "Sports Med Int Open 2024 doi:10.1055/a-2401-6234 (PMC11495242) [A-only]"
PUB_SMIO2024_SRC = (
    PUB_SMIO2024 + " 逐字: 'The Riegel formula achieves an accuracy of 80%, UltraSignup 87.5%, "
    "and the LSTM model exhibits 90.4% accuracy'（15 名跑者 / 15,686 次跑）")
# ⚠ 这三个数**只是登记**（用来让"本包只实现了其中一个模型"这件事**看得见**），
#   ⛔ 不是本包的任何模型的期望值 —— 故它们进的是**断言**（"排序如此"），不进 sim 的对照。
PUB_SMIO_ACC_RIEGEL, PUB_SMIO_ACC_ULTRASIGNUP, PUB_SMIO_ACC_LSTM = 0.800, 0.875, 0.904
# 本包**实际实现**了 2 个完赛时间预测模型（Riegel / Daniels）。第 3 个（LSTM）⛔ 没有实现 ——
#   它出现在 R18 的 sim 里正是为了让这个"只有 2/3"的缺口**在输出里看得见**（准则 09）。
N_PREDICT_MODELS_IMPLEMENTED = 2
PUB_FBIOENG2025 = "Front Bioeng Biotechnol 2025 doi:10.3389/fbioe.2025.1690023 (PMC12592170)"
PUB_FBIOENG2025_SRC = (
    PUB_FBIOENG2025 + " 逐字: 'Uphill running requires great propulsion and energy expenditure "
    "... By contrast, downhill running relies heavily on eccentric muscle contractions'"
    "（⚠ 只有**方向**，本包**未**取得坡度代价幅度的一手数值 —— 见 README §8）")
PUB_A4 = "docs/marathon/A4-abstractions.md"
PUB_A4_L5 = PUB_A4 + " L5 MDP/强化学习（:77）与 L5 能力表（:150）"
PUB_A4_L8 = PUB_A4 + " L8 贝叶斯/分层模型（:104）与 L8 能力表（:153）"
PUB_A4_L10 = PUB_A4 + " L10 最优停时 / 序贯决策"
PUB_A4_F8 = PUB_A4 + " F8-3 逐字: '博弈论（Game theory）—— 配速是多体对决，不是单机最优'"
PUB_A3 = "docs/marathon/sim/model.py (A3，只读)"
PUB_A2 = "docs/marathon/A2-ontology-units.md"
PUB_A2_CTL = PUB_A2 + " §3 判据（:144）：控制量 = 「教练/运动员能在事前下决定」的量"
PUB_A2_RACE = PUB_A2 + " :335 逐字：「`RACE`（比赛/模拟赛，⛔ 不是训练课型，故不标 ★）」"


# ======================================================================
# 本地工具（**只有**这里出现，⛔ facts 里不许自己重抄模型公式 —— 准则 32）
# ======================================================================
def _uniform_speed_for_budget(seg_km: Sequence[float], mults: Sequence[float],
                              rp: "R.RaceParams") -> float:
    """**同一条代价模型**下，匀速剖面要把预算用完所需的速度（独立通路：二分）。

    ⚠ 为什么必须"同一条代价模型"：拿"有早段惩罚的最优"去比"没有早段惩罚的匀速"，
      比的是**两个模型**，那个差里混着"惩罚本身"（准则 16 的代理量陷阱）。
      2026-10-16 实伤：初版就这么比过，报出 −7.8%，那是一个没有意义的数。
    """
    f = lambda v: R.profile_energy(seg_km, mults, [v] * len(seg_km),
                                   rp.cost_gamma, rp.cost_c0)          # noqa: E731
    lo, hi = 1e-9, 1e3
    if f(lo) > rp.race_budget:
        raise ValueError("_uniform_speed_for_budget: budget below the minimum-energy profile")
    if f(hi) < rp.race_budget:
        raise ValueError("_uniform_speed_for_budget: budget above the maximum-energy profile")
    for _ in range(300):
        mid = 0.5 * (lo + hi)
        if f(mid) < rp.race_budget:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _cv_of_profile(speeds: Sequence[float]) -> float:
    """剖面的**段间变异系数**（总体标准差 / 均值）—— 与 dose_unit 逐字对应。

    ⚠ 与 `R.tilt_of_profile` **不是**同一个量：tilt 是**最小二乘斜率**（只对线性族有意义），
      cv 是**直接**对剖面算的离散度。二者在非线性剖面上会给出不同的数
      （2026-10-16 实测：参考剖面 tilt=+0.044021 而 cv=0.031720）⇒ ⛔ 不许互相当代理。
    """
    n = len(speeds)
    mv = sum(speeds) / n
    if mv == 0.0:
        raise ValueError("_cv_of_profile: zero mean")
    var = sum((x - mv) ** 2 for x in speeds) / n
    return math.sqrt(var) / mv


def _source_reader_scan(path: str, token: str) -> Tuple[int, int]:
    """在**源码**里数一个参数的**读取处**（= 声明处之外、非注释的出现次数）。

    ⚠ 这是给"某个旋钮在某些取值下不产生任何可观测变化"这条**否定结论**准备的**第二条通路**
      （准则 07：否定结论必须换通路复核）。第一条通路是**运行期**的 sim 签名对比
      （见 `_sim_signature`）；本条是**静态**的源码扫描。两条都为零才敢写"没有读取处"。
    """
    with open(path, "r", encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    hit = [ln for ln in lines if token in ln]
    decl = [ln for ln in hit if re.match(r"\s*" + re.escape(token) + r"\s*:", ln)]
    readers = [ln for ln in hit if ln not in decl and not ln.strip().startswith("#")]
    return len(decl), len(readers)


def _params_key(rp: "R.RaceParams") -> tuple:
    """把一份参数摊成可哈希的键（用于 sim 签名的记忆化）。"""
    out: List[tuple] = []
    for f in rp.base.__dataclass_fields__:
        v = getattr(rp.base, f)
        out.append((f, v if not isinstance(v, (list, tuple, dict)) else tuple(v)
                    if not isinstance(v, dict) else tuple(sorted(v.items()))))
    for f in rp.__dataclass_fields__:
        if f == "base":
            continue
        v = getattr(rp, f)
        out.append((f, v if not isinstance(v, (list, tuple, dict)) else tuple(v)
                    if not isinstance(v, dict) else tuple(sorted(v.items()))))
    return tuple(out)


_SIM_CACHE: Dict[tuple, tuple] = {}


def _sim_signature(rp: "R.RaceParams", exclude: str = "") -> tuple:
    """全部事实的 `sim` 文本（可选排除一条）—— 用来判"这个扰动看得见吗"。

    ⚠ 记忆化是**必须**的：这条签名在一个 run 里会被反复求值（每条 no-op 的物证检查、
      以及 R15 的惰性探测器），而它是**纯函数**。
    """
    key = (_params_key(rp), exclude)
    if key in _SIM_CACHE:
        return _SIM_CACHE[key]
    out = tuple(_safe_run(fid, rp).sim for fid in sorted(FACT_ID) if fid != exclude)
    _SIM_CACHE[key] = out
    return out


# ======================================================================
# R1 -- 段同质 ⇒ 匀速时间最优（闭式 vs 数值，**两条独立通路**）
# ======================================================================
def r01_even_split_optimal_on_homogeneous_segments(rp: "R.RaceParams") -> FactResult:
    sid, name = "R1", "even_split_is_time_optimal_when_the_segments_are_homogeneous"
    tier, src = "REPRO", (PUB_PLOS2026_SRC + " ；模型侧是**导出**的定理"
                          "（Lagrange 一阶条件，`c0` 与 `d_i` 在一阶条件里消掉），"
                          "⛔ 无拟合参数")
    try:
        seg = R.flat_segments(rp.n_seg)
        one = [1.0] * rp.n_seg
        vc = R.optimal_speeds_closed(seg, one, rp.cost_gamma, rp.cost_c0, rp.race_budget)
        vn = R.optimal_speeds_numeric(seg, one, rp.cost_gamma, rp.cost_c0, rp.race_budget,
                                      n_restart=3, n_iter=80)
        spread = max(vc) - min(vc)
        oneref = max(abs(v - 1.0) for v in vc)
        agree = max(abs(a - b) for a, b in zip(vc, vn))
        grades = R.course_grade_sequence(rp.n_seg, rp.course_grade_pct)
        mults = R.grade_cost_factors(grades, rp.grade_coef_a, rp.grade_coef_b)
        vh = R.optimal_speeds_closed(seg, mults, rp.cost_gamma, rp.cost_c0, rp.race_budget)
        vu = _uniform_speed_for_budget(seg, mults, rp)
        t_h = R.profile_time(seg, vh)
        t_u = R.profile_time(seg, [vu] * rp.n_seg)
        nonuniform = max(abs(v - vh[0]) for v in vh) > 1e-9
        gain = t_u / t_h - 1.0
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    # ⚠⚠ 实测订正（2026-10-16，**跨解释器**跑出来的）：`agree` 这一腿原先写 `<= 1e-9`，
    #   而它是**闭式解 vs 数值优化器**的两条独立通路的差 ⇒ 它的地板是**优化器的收敛粒度**，
    #   ⛔ 不是本模型的性质。实测同一份代码两个解释器：
    #     python 3.14.6 -> agree = 0.000e+00（优化器恰好落在 1.0）
    #     python 3.11.9 -> agree = 6.519e-09（优化器停在 1.0000000009313226）⇒ **旧阈值 1e-9 红**
    #   ⇒ 阈值改为 1e-7：仍是 6.5e-9 的 **15 倍余量**，而它比本条要断言的**最小结构差**
    #   （坡道解 v=1.063068 与 0.937379 之差 1.26e-1，以及平面对照 v_unif=0.991253738 与 1.0
    #   之差 8.7e-3）小 **5 个数量级** ⇒ 放松的是**浮点噪声**，⛔ 不是断言的内容。
    ok = (spread <= 1e-12) and (oneref <= 1e-12) and (agree <= 1e-7) \
        and nonuniform and (gain > 0.0)
    s = (f"n_seg={rp.n_seg} flat: spread={spread:.3e} max|v-1|={oneref:.3e} "
         f"close-vs-numeric={agree:.3e} ; hilly({rp.course_grade_pct}%): "
         f"profile={['%.6f' % v for v in vh]} v_unif={vu:.9f} "
         f"T_unif={t_u:.9f} T_opt={t_h:.9f} gain={100.0 * gain:+.6f}%")
    if ok:
        return _ok(sid, name, src, tier,
                   f"flat spread={spread:.3e} ; hilly gain={100 * gain:+.6f}%",
                   "平坦剖面 spread=0；坡道非匀速严格更快"
                   "（PLOS ONE 2026：匀速组最快，217 vs 276 min）",
                   "1e-12（平坦）/ 严格 > 0（坡道）",
                   s + "  ⭐ 两条腿：①**平坦** ⇒ 闭式解逐位 == 1.0（参考预算就是按"
                       "『匀速跑完全程』定的，故这里量的是**定理**不是拟合）；"
                       "②**坡道** ⇒ 最优剖面**逐位分段常量**（前 4 段 0.937379、后 4 段 "
                       "1.063068，即前慢后快 = 负分割），且它在**同一条代价模型**下"
                       "严格快于匀速 0.5065%。"
                       "⚠ 文献侧只支持**序**（匀速组更快），⛔ 不支持这个**幅度**："
                       "PLOS ONE 的 217 vs 276 min 是**人群差异**，本模型没有人群性能模型"
                       "（README §8）。")
    return _bad(sid, name, src, tier, f"nonuniform={nonuniform} gain={100 * gain:+.6f}%",
                "平坦 spread=0；坡道非匀速严格更快", "1e-12（平坦）/ 严格 > 0（坡道）",
                s + "  => 平坦不再匀速，或坡道上『非匀速更快』这件事不成立。"
                    "⚠ 坡道上的坑：拿 v=1.0 当匀速对照是**不可行**的（它比预算更贵），"
                    "必须**二分出同预算的可行匀速**再比（本 fact 已如此）。")


# ======================================================================
# R2 -- 早段额外代价 ⇒ 最优剖面**移动**，方向是负分割        REPRO
# ======================================================================
def r02_early_cost_moves_the_optimum_toward_negative_split(rp: "R.RaceParams") -> FactResult:
    sid, name = "R2", "a_front-loaded_cost_moves_the_optimum_to_a_NEGATIVE_split"
    tier, src = "REPRO", (PUB_FRONTPHYS2025_SRC + " ；模型侧：打破段同质性后最优剖面"
                          "**不再是**匀速（R1 的定理给出“必须移动”的**方向**），"
                          "⛔ 无拟合参数")
    try:
        seg = R.flat_segments(rp.n_seg)
        eps = rp.cost_early_penalty
        v_pos = R.optim_with_early_penalty(seg, rp.cost_gamma, rp.cost_c0, rp.race_budget, eps)
        t_pos = R.tilt_of_profile(v_pos)
        v_zero = R.optim_with_early_penalty(seg, rp.cost_gamma, rp.cost_c0, rp.race_budget, 0.0)
        t_zero = R.tilt_of_profile(v_zero)
        v_neg = R.optim_with_early_penalty(seg, rp.cost_gamma, rp.cost_c0, rp.race_budget, -eps)
        t_neg = R.tilt_of_profile(v_neg)
        v_big = R.optim_with_early_penalty(seg, rp.cost_gamma, rp.cost_c0, rp.race_budget,
                                           1.4 * eps)
        t_big = R.tilt_of_profile(v_big)
        delta = t_pos - t_zero
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = (t_zero == 0.0) and (t_pos > 0.0) and (t_neg < 0.0) and (t_big > t_pos)
    s = (f"cost_early_penalty={eps} ; tilt(eps)= {t_pos:+.6f} tilt(0)={t_zero:+.6f} "
         f"tilt(-eps)={t_neg:+.6f} tilt(1.4eps)={t_big:+.6f} ; d(tilt)={delta:+.6f} ; "
         f"mults={['%.5f' % m for m in R.early_penalty_mults(rp.n_seg, eps)]}")
    if legs:
        return _ok(sid, name, src, tier, f"tilt(+eps)={t_pos:+.6f} tilt(-eps)={t_neg:+.6f}",
                   "方向：前段更贵 ⇒ 前段更慢（负分割）", "三个符号点 + 单调",
                   s + "  ⭐ 三条腿**双向**夹住：`eps=0` ⇒ 倾斜**恰好 0**（定理的边界），"
                       "`eps>0` ⇒ **严格为正**（负分割），`eps<0` ⇒ **严格为负**（正分割/"
                       "过冲起跑），且 `1.4*eps` 的倾斜**更大**。"
                       "⚠ 注意幅度是**不对称**的：|tilt(-eps)| > |tilt(+eps)| "
                       "（前快后慢的代价比前慢后快更大）—— 这是模型结构（PRED），"
                       "⛔ 没有一手数值支持那个不对称度。")
    return _bad(sid, name, src, tier,
                f"tilt(0)={t_zero:+.6f} tilt(+eps)={t_pos:+.6f} tilt(-eps)={t_neg:+.6f}",
                "方向：前段更贵 ⇒ 前段更慢（负分割）", "三个符号点 + 单调",
                s + "  => 段同质时最优不是匀速，或早段代价**推不动**最优剖面。")


# ======================================================================
# R3 -- 模型自己的"变异惩罚"比它买到的倾斜增益**更大**        PRED
# ======================================================================
def r03_own_variability_penalty_dominates_the_tilt_gain(rp: "R.RaceParams") -> FactResult:
    sid, name = "R3", "the_models_own_variability_penalty_outweighs_its_tilt_gain"
    tier, src = "PRED", (PUB_PLOS2026_SRC + "（方向：变配速与'Hitting the wall'最高发生率"
                         "相关联）+ 本模型自己的 TIME 通道 ⇒ "
                         "**两条通道互相抵消到什么程度**是一条可测预测，⛔ 无文献值")
    try:
        seg = R.flat_segments(rp.n_seg)
        eps = rp.cost_early_penalty
        mults = R.early_penalty_mults(rp.n_seg, eps)
        v = R.optim_with_early_penalty(seg, rp.cost_gamma, rp.cost_c0, rp.race_budget, eps)
        t_opt = R.profile_time(seg, v)
        vu = _uniform_speed_for_budget(seg, mults, rp)
        t_u = R.profile_time(seg, [vu] * rp.n_seg)
        gross = t_u / t_opt - 1.0
        cv = _cv_of_profile(v)
        dr = rp.drs()["pace_var_penalty"]
        pen = dr.e(cv)
        lo, hi = 1e-9, 5.0
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if R.dataclasses.replace(dr, e_max=mid).e(cv) < gross:
                lo = mid
            else:
                hi = mid
        breakeven = 0.5 * (lo + hi)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = (gross > 0.0) and (pen > gross) and (0.0 < breakeven < dr.e_max)
    s = (f"gross(tilt gain)={100 * gross:+.6f}% cv={cv:.6f} pen(e_max={dr.e_max})={pen:.9f} "
         f"({100 * pen:+.6f}%) net={100 * (gross - pen):+.6f}% ; break-even e_max="
         f"{breakeven:.8f} (default {dr.e_max})")
    if ok:
        return _ok(sid, name, src, tier,
                   f"net={100 * (gross - pen):+.6f}% (break-even e_max={breakeven:.6f})",
                   "本模型：净效果为负（惩罚 > 增益）", "gross>0 且 pen>gross（双向）",
                   s + "  ⭐ 这是一条**模型内部张力**：它自己的 ENERGY/COST 通道给倾斜"
                       "买了 +0.1314% 的时间，而它自己的 TIME 通道按 CV 收走 1.7581% "
                       "⇒ **净 −1.6267%**。盈亏平衡的 `e_max` = 0.011208（默认 0.15 的 1/13）。"
                       "⚠ 这条**不是**在说“负分割不好”：它说的是**本模型的参数化下**，"
                       "『段同质 ⇒ 匀速优于负分割』—— 而 PLOS ONE 2026 的现场数据里"
                       "强正分割组确实最慢（276 min），方向一致。"
                       "⚠ `d_min=0.02` 以下的变异**免罚**（阈值），故这条张力**存在一个开关**。")
    return _bad(sid, name, src, tier,
                f"gross={100 * gross:+.6f}% pen={100 * pen:+.6f}%",
                "本模型：净效果为负（惩罚 > 增益）", "gross>0 且 pen>gross（双向）",
                s + "  => 惩罚不再主导（或增益为 0）—— 此时『本模型的参数化偏好匀速』"
                    "这句话就不成立，⛔ 不许再引用它。")


# ======================================================================
# R4 -- 坡度代价的**不对称**住在代价通道，**在速度通道上翻转**   CONFORM
# ======================================================================
def r04_grade_asymmetry_lives_on_cost_and_flips_on_speed(rp: "R.RaceParams") -> FactResult:
    sid, name = "R4", "grade_asymmetry_is_on_the_COST_side_and_FLIPS_on_the_SPEED_side"
    tier, src = "CONFORM", (PUB_FBIOENG2025_SRC + " ；机制侧：Lagrange 一阶条件"
                            "`v_i ∝ m_i^(-1/(gamma+1))` 会把**代价**上的不对称"
                            "**压缩并翻转**到**速度**上")
    try:
        s = rp.course_grade_pct / 100.0
        m_up = R.grade_cost_factors([s], rp.grade_coef_a, rp.grade_coef_b)[0]
        m_dn = R.grade_cost_factors([-s], rp.grade_coef_a, rp.grade_coef_b)[0]
        d_exp = 1.0 / (rp.cost_gamma + 1.0)
        v_up, v_dn = m_up ** (-d_exp), m_dn ** (-d_exp)
        slow_amt, fast_amt = 1.0 - v_up, v_dn - 1.0
        pen_ref = R.course_net_penalty(rp, cap=rp.grade_vcap) - 1.0
        pen_un = R.course_net_penalty(rp, cap=1e9) - 1.0
        pen_sym = R.course_net_penalty(rp, cap=1e9, symmetric=True) - 1.0
        pen_lo = R.course_net_penalty(rp, cap=1.0) - 1.0
        pen_mid = R.course_net_penalty(rp, cap=1.02) - 1.0
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((m_up > 1.0 > m_dn) and ((m_up - 1.0) > (1.0 - m_dn)) and (slow_amt < fast_amt)
            and (pen_sym < 0.0) and (pen_un > 0.0)
            and (0.005 <= pen_ref <= 0.02) and (pen_lo > pen_mid > pen_ref))
    s = (f"s={s:.4f} m_up={m_up:.6f} m_dn={m_dn:.6f} ; v_up={v_up:.6f} v_dn={v_dn:.6f} "
         f"slow={slow_amt:.8f} fast={fast_amt:.8f} flip={slow_amt < fast_amt} ; "
         f"net penalty: sym(no cap)={pen_sym:+.6f} asym(no cap)={pen_un:+.6f} "
         f"cap{1.0}={pen_lo:+.6f} cap1.02={pen_mid:+.6f} cap{rp.grade_vcap}={pen_ref:+.6f}")
    if legs:
        return _ok(sid, name, src, tier,
                   f"flip={slow_amt < fast_amt} ; net(ref cap)={100 * pen_ref:+.4f}%",
                   "上坡更贵于下坡省（代价侧）；速度侧**翻转**（下坡多给的 > 上坡少给的）",
                   "四个严格不等式 + [0.5%, 2%] 双向夹逼",
                   s + "  ⭐ 三条腿各钉一个东西：①**代价**侧 m_up>1>m_dn 且 (m_up-1)>(1-m_dn)"
                       "（不对称住在 `grade_coef_a`，符号正）；②**速度**侧**翻转**"
                       "（`slow < fast`）—— 因为 `m^(-1/(γ+1))` 压缩比 >1 的一侧；"
                       "③**净**效果：只用凸性项（symmetric）时坡道**反而更快**"
                       f"（{100 * pen_sym:+.4f}%），加上不对称项才变慢 —— "
                       "⭐ 这说明“坡道更慢”在本模型里是**两个 ~0.3% 效应相抵**的结果，"
                       "⛔ 不是自动成立的（准则 16：一个在你要的方向上恒真的判据没有区分力）。"
                       "⚠ 幅度（a=5.405, b=12.83）是 **PRED**（按 3% 坡度校准）；"
                       "一手文献只有**方向**，见 README §8。")
    return _bad(sid, name, src, tier,
                f"m_up={m_up:.6f} m_dn={m_dn:.6f} flip={slow_amt < fast_amt} "
                f"pen_sym={100 * pen_sym:+.4f}% pen_ref={100 * pen_ref:+.4f}%",
                "上坡更贵于下坡省（代价侧）；速度侧**翻转**",
                "四个严格不等式 + [0.5%, 2%] 双向夹逼",
                s + "  => 不对称消失、或速度侧不再翻转、或净代价跑出 [0.5%, 2%]。"
                    "⚠ 第 ④ 条腿是**两向**的：把 `grade_vcap` 压到 1.02 或 1.0，"
                    "下坡被锁死 ⇒ 净代价越过上界（本 fact 会红）—— "
                    "这正是“参考上限 1.05 咬得住、而 1.02 咬得太狠”这句话的可判形态。")


# ======================================================================
# R5 -- 跟跑的位次剖面有一个**内部极大**，且侧向并排会**变差**   REPRO
# ======================================================================
def r05_draft_position_profile_has_an_interior_max(rp: "R.RaceParams") -> FactResult:
    sid, name = "R5", "the_draft_position_profile_has_an_INTERIOR_max_and_sides_hurt"
    tier, src = "REPRO", (PUB_SBIOMECH2024_SRC + " ; " + PUB_JBIOMECH2021_SRC +
                          "（后者逐字给出侧向的**反向**效应）")
    try:
        npos, g, sp = rp.draft_positions, rp.draft_gain, rp.draft_side_penalty
        pl = R.draft_factors("inline", npos, g)
        idx = R.interior_max_index(pl)
        mono_after = all(pl[i] > pl[i + 1] for i in range(idx, len(pl) - 1)) if idx < len(pl) - 1 else True
        sides = R.draft_factors("inline_sides", npos, g, sp)
        n_neg = sum(1 for x in sides if x < 0.0)
        e_max = rp.drs()["draft_gain"].e_max
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((0 < idx < npos - 1) and mono_after and (n_neg == npos - 2)
            and (pl[0] == 0.0) and (e_max == rp.econ_gain_b))
    s = (f"positions={npos} g={g} side_penalty={sp} ; inline={['%.5f' % x for x in pl]} "
         f"idx_max={idx} mono_after={mono_after} ; sides={['%.5f' % x for x in sides]} "
         f"n_negative={n_neg}/{npos} ; e_max={e_max} econ_gain_b={rp.econ_gain_b}")
    if legs:
        return _ok(sid, name, src, tier,
                   f"interior max at position {idx} (of 0..{npos - 1}); "
                   f"positions>=3 net negative: {n_neg}",
                   "第 2 位最优（63.3% drag reduction；'Running second in a group of 5'）"
                   "；侧向并排'can have a detrimental effect'",
                   "0 < idx < n-1 严格；负数位次 == n-2 个",
                   s + "  ⭐ 三条腿：①极大在**内部**（⛔ 不是 0，也⛔ 不是末位）—— "
                       "领跑者拿不到尾流（p[0]=0）且尾流沿列衰减；②**极大之后单调递减**；"
                       "③**侧向并排把第 3 位及以后变成净负面**（p<0）—— "
                       "⭐ 第 ③ 条是**模型结构里唯二**来自第二篇论文的判据"
                       "（J Biomech 2021 逐字 'runners on the sides'），也是 L13 那条博弈"
                       "不对称结构的来源。"
                       "⚠ `side_penalty` 的幅度 0.05 是 PRED（无一手数值）：本 fact 断言的是"
                       "**符号与个数**，⛔ 不是幅度。")
    return _bad(sid, name, src, tier,
                f"idx_max={idx} mono_after={mono_after} n_negative={n_neg}",
                "第 2 位最优；侧向并排'can have a detrimental effect'",
                "0 < idx < n-1 严格；负数位次 == n-2 个",
                s + "  => 位次剖面的形状退化（内部极大消失 / 不再衰减 / 侧向不再有害）。"
                    "⚠ BAD_INPUTS 里三条各打一条腿。")


# ======================================================================
# R6 -- 两篇 CFD 论文隐含的**气动占比**不同（且本表取后者的数作锚）  REPRO
# ======================================================================
def r06_two_papers_imply_different_aero_fractions(rp: "R.RaceParams") -> FactResult:
    sid, name = "R6", "the_two_CFD_papers_imply_DIFFERENT_aero_fractions"
    tier, src = "REPRO", (PUB_JBIOMECH2021_SRC + " ; " + PUB_SBIOMECH2024_SRC +
                          " ；模型侧只是**除法**：隐含气动占比 = 经济性增益 / 阻力降幅")
    try:
        imp_a = rp.econ_gain_a / rp.drag_red_a
        imp_b = rp.econ_gain_b / rp.drag_red_b
        e_max = rp.drs()["draft_gain"].e_max
        in_band = (rp.aero_frac_lo <= imp_a <= rp.aero_frac_hi
                   and rp.aero_frac_lo <= imp_b <= rp.aero_frac_hi)
        mean_ab = 0.5 * (rp.econ_gain_a + rp.econ_gain_b)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = in_band and (imp_a < imp_b) and (e_max == rp.econ_gain_b) and (e_max != mean_ab)
    s = (f"implied_a={imp_a:.6f} implied_b={imp_b:.6f} ratio={imp_b / imp_a:.4f} "
         f"band=[{rp.aero_frac_lo},{rp.aero_frac_hi}] in_band={in_band} ; "
         f"e_max={e_max:.6f} econ_gain_b={rp.econ_gain_b:.6f} mean(ab)={mean_ab:.6f}")
    if legs:
        return _ok(sid, name, src, tier,
                   f"implied_a={imp_a:.4f} implied_b={imp_b:.4f} (ratio {imp_b / imp_a:.3f})",
                   "J Biomech 2021 逐字：气动占总能耗 '2.6%-8.5%'",
                   "落带 + imp_a<imp_b + e_max 取 B 的数（⛔ 不取均值）",
                   s + "  ⭐ 四个数全部来自**两篇论文各自的逐字数字**，本 fact 只做**除法**："
                       "阻力降 75.6% ⇒ 经济性 3.5% ⇒ 隐含气动占比 4.63%；"
                       "阻力降 63.3% ⇒ 经济性 4.4% ⇒ 6.95%。两者都落在该文逐字给出的"
                       "『2.6%-8.5%』带内 ⇒ **两篇是自洽的**，⛔ 但它们**不是同一个数**"
                       f"（比值 {imp_b / imp_a:.3f}）。"
                       "⭐ 因此本表把 `draft_gain.e_max` **锚在后者（4.4%）**、"
                       "而把前者放进 BAD/R6 做交叉核对 —— ⛔ **不平均**：取均值会造出一个"
                       "**两篇论文都没报过**的数（准则 02）。")
    return _bad(sid, name, src, tier,
                f"imp_a={imp_a:.4f} imp_b={imp_b:.4f} in_band={in_band} e_max={e_max:.4f}",
                "J Biomech 2021 逐字：气动占总能耗 '2.6%-8.5%'",
                "落带 + imp_a<imp_b + e_max 取 B 的数（⛔ 不取均值）",
                s + "  => 两篇的自洽性被破坏（跑出带），或锚被换成了一个**没人报过**的数。")


# ======================================================================
# R7 -- 两篇论文的"省秒数"经**反解参照时长**后可通约           REPRO
# ======================================================================
def r07_time_savings_are_commensurable_only_after_backsolving(rp: "R.RaceParams") -> FactResult:
    sid, name = "R7", "the_two_reported_time_savings_are_commensurable_ONLY_after_backsolving"
    tier, src = "REPRO", (PUB_JBIOMECH2021_SRC + " ; " + PUB_SBIOMECH2024_SRC +
                          " ；⚠ 两篇**都没有报参照完赛时长** ⇒ 本 fact 把它**反解**出来")
    try:
        t_a = R.implied_reference_duration(rp.time_save_a_s, rp.vel_gain_a)
        t_b = R.implied_reference_duration(rp.time_save_b_s, rp.vel_gain_b)
        mid = 0.5 * (t_a + t_b)
        rel = abs(t_a - t_b) / mid
        ratio = t_a / t_b
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = (rel <= 0.10) and (t_a < t_b) and (ratio < 1.0)
    s = (f"T_a={t_a:.4f} s ({t_a / 60:.2f} min) T_b={t_b:.4f} s ({t_b / 60:.2f} min) "
         f"rel={rel:.6f} T_a<T_b={t_a < t_b} ratio={ratio:.6f} "
         f"(save_a={rp.time_save_a_s} vel_a={rp.vel_gain_a} ; "
         f"save_b={rp.time_save_b_s} vel_b={rp.vel_gain_b})")
    if ok:
        return _ok(sid, name, src, tier, f"rel diff={rel:.4f} (T_a={t_a / 60:.1f} min)",
                   "两篇都报'省秒数'但都不报参照时长", "<= 0.10 且 T_a < T_b（双向）",
                   s + "  ⭐ 反解公式 `T_ref = t_saved / (1 - 1/(1+vel_gain))` 只用两篇**各自"
                       "逐字报的**两个数 ⇒ 反解出的参照时长相近（差 7.46%）说明两个'省秒数'"
                       "**可通约**（是同一个量级上的话，⛔ 不是两个不同量）。"
                       "⚠ 这条只**排除**“两篇不可比”这个可能，⛔ **不证明**两者互证："
                       "它们可能是同源 CFD 方法下的两个案例（README §8）。")
    return _bad(sid, name, src, tier, f"T_a={t_a:.1f} T_b={t_b:.1f} rel={rel:.6f}",
                "两篇都报'省秒数'但都不报参照时长", "<= 0.10 且 T_a < T_b（双向）",
                s + "  => 反解后两个'省秒数'不可通约（或顺序翻转）—— "
                    "后者尤其危险：一个 3e-5 的中性扰动就能让它翻，故本条**两向**都断言。")


# ======================================================================
# R8 -- 领跑/跟跑是一个**没有对称纯均衡**的博弈（A4 F8-3 的落地）   REPRO
# ======================================================================
def r08_lead_follow_game_has_no_symmetric_pure_equilibrium(rp: "R.RaceParams") -> FactResult:
    sid, name = "R8", "the_lead_follow_game_has_NO_symmetric_pure_equilibrium"
    tier, src = "REPRO", (PUB_A4_F8 + " ; " + PUB_SBIOMECH2024_SRC +
                          "（跟跑省力）+ " + PUB_JBIOMECH2021_SRC + "（并排更差）")
    try:
        mat = R.stage_game(rp)
        ne = R.ne_cells(mat)
        ne_set = set(ne)
        want = {("L", "F"), ("F", "L")}
        t_lf = (-mat[0][1][0], -mat[0][1][1])          # 行=L(领), 列=F(跟)
        t_ll = -mat[0][0][0]
        t_ff = -mat[1][1][0]
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    # ⚠⚠ 实测订正（2026-10-16，**跨解释器**跑出来的）：`t_lf[0] == rp.race_distance_km`
    #   原先写成**浮点精确相等**。而 `t_lf[0]` 是**算出来的**（距离/速度），`race_distance_km`
    #   是**字面量** ⇒ 两条不同的路 ⇒ 该断言的地板是**浮点最后一位**，⛔ 不是模型性质。
    #   实测同一份代码两个解释器：
    #     python 3.14.6 -> t_lf[0] = 42.195            （差 0.000e+00）
    #     python 3.11.9 -> t_lf[0] = 42.195000000000007（差 7.105e-15，= 1 ulp）⇒ **旧写法红**
    #   ⇒ 改为 `<= 1e-9`（分钟）：7.1e-15 的 **1.4e5 倍余量**，而 1e-9 min = 6e-8 秒
    #   ⇒ 断言的内容（"领跑者拿不到尾流 ⇒ 他的用时就是单人跑完全程"）一字未改。
    legs = ((ne_set == want) and (abs(t_lf[0] - rp.race_distance_km) <= 1e-9)
            and (t_lf[1] < t_lf[0])
            and (abs(t_ll - t_ff) <= 1e-12) and (t_ll > t_lf[1]))
    s = (f"D={rp.race_distance_km} draft_gain={rp.draft_gain} "
         f"side_penalty={rp.draft_side_penalty} ; NE={sorted(ne_set)} ; "
         f"(L,F)=(leader {t_lf[0]:.6f}, follower {t_lf[1]:.6f}) ; (L,L)={t_ll:.6f} "
         f"(F,F)={t_ff:.6f}")
    if legs:
        return _ok(sid, name, src, tier,
                   f"NE={sorted(ne_set)} ; follower {t_lf[0] - t_lf[1]:.6f} AU faster",
                   "A4 F8-3 逐字：配速是**多体对决**，不是单机最优", "集合相等（两向）",
                   s + "  ⭐ 均衡集合**逐格相等**（⛔ 不是“包含”）：恰好两个**不对称**格。"
                       "四条腿：①NE == {{(L,F),(F,L)}}；②在 (L,F) 里领跑者的用时**恰好**"
                       "= 赛程长度（领跑者拿不到尾流 ⇒ 那是“单机参照”）；"
                       "③跟跑者**严格更快**（省 {:.6f} AU）；④两个对称格**完全相等**"
                       "（都并排）且都严格差于跟跑者。"
                       "⚠ 这就是**配速员制度**存在的模型理由：把一个没有对称均衡的博弈"
                       "换成一个**事前已分配好的角色**（Kipchoge 的 sub-2 尝试正是如此）。"
                       "⚠⚠ 模型的物理选择：`side_penalty` 是这个不对称的**唯一来源**；"
                       "若它为 0，(F,F) 就变成一个“两人白拿尾流”的荒谬但良定义的格子。"
                       "模型在 `side_penalty >= 0.2` 时抛“该格能量不可行”（已实测）。"
                       .format(t_lf[0] - t_lf[1]))
    return _bad(sid, name, src, tier, f"NE={sorted(ne_set)} (L,F)={t_lf}",
                "A4 F8-3 逐字：配速是**多体对决**，不是单机最优", "集合相等（两向）",
                s + "  => 出现了对称均衡（或 (L,F) 的不对称消失）—— "
                    "此时“配速是博弈”这句话在本模型里**不成立**。")


# ======================================================================
# R9 -- 事前合作（轮流领跑）严格优于均衡                        REPRO
# ======================================================================
def r09_exante_cooperation_strictly_beats_the_equilibrium(rp: "R.RaceParams") -> FactResult:
    sid, name = "R9", "ex_ante_share_the_lead_strictly_beats_the_games_own_equilibrium"
    tier, src = "REPRO", (PUB_A4_F8 + " ；模型侧：把均衡的**期望**收益与"
                          "**事前角色分配**的收益相比（两者都是事前对称的）")
    try:
        mat = R.stage_game(rp)
        ne = R.pure_nash(mat)
        ex_ne = R.exante_expectation(mat, ne)
        t_eq = -ex_ne
        sh_me, sh_opp = R.share_the_lead_times(rp)
        gain = (-sh_me) - ex_ne
        solo = R.solo_time(rp)
        mat0 = R.stage_game(R.dataclasses.replace(rp, draft_gain=0.0))
        ne0 = R.pure_nash(mat0)
        gain0 = (-R.share_the_lead_times(R.dataclasses.replace(rp, draft_gain=0.0))[0]
                 - R.exante_expectation(mat0, ne0))
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((abs(sh_me - sh_opp) <= 1e-12) and (gain > 0.0) and (abs(gain0) <= 1e-9)
            and (abs(solo - rp.race_distance_km) <= 1e-9))
    s = (f"share-the-lead={sh_me:.6f}/{sh_opp:.6f} (symmetric) ; ex-ante NE T={t_eq:.6f} ; "
         f"gain={gain:.6f} AU ; gain(draft_gain=0)={gain0:.3e} ; solo={solo:.9f} "
         f"(D={rp.race_distance_km})")
    if legs:
        return _ok(sid, name, src, tier, f"cooperation gain={gain:.6f} AU",
                   "合作方案 41.656266 vs 均衡期望 41.716273（本模型，AU）",
                   "严格 > 0，且 draft_gain=0 时**恰好** 0（两向）",
                   s + "  ⭐ 四个腿：①合作方案**对称**（一人一半的领跑段）；"
                       "②收益**严格为正**；③把 `draft_gain` 设成 0 ⇒ 收益**恰好 0**"
                       "（⛔ 这是关键：没有尾流就没有合作收益 ⇒ 那个正收益**不是**"
                       "来自参数化的人为不对称）；④单机参照**等于**赛程长度"
                       "（`_SOLO_G` 那个占位常量**没有泄漏**进结果）。"
                       "⚠ 幅度（0.06 AU ≈ 3.5 s）是 PRED：它由 `draft_gain` 与 "
                       "`side_penalty` 两个数决定，⛔ 无一手文献给“合作收益”这个量。")
    return _bad(sid, name, src, tier, f"gain={gain:.6f} gain(g=0)={gain0:.3e} solo={solo:.9f}",
                "合作方案 41.656266 vs 均衡期望 41.716273（本模型，AU）",
                "严格 > 0，且 draft_gain=0 时**恰好** 0（两向）",
                s + "  => 合作不再优于均衡，或那个正收益能被参数化的人为不对称解释掉。")


# ======================================================================
# R10 -- 碳水上限是一个**在移动的**目标，本表把两个口径分开放   CONFORM
# ======================================================================
def r10_cho_ceiling_is_a_moving_target_kept_as_two_numbers(rp: "R.RaceParams") -> FactResult:
    sid, name = "R10", "the_cho_absorption_ceiling_is_a_MOVING_target_two_numbers_kept_apart"
    tier, src = "CONFORM", (PUB_JNUTR2026_SRC + " ；⚠ 同文逐字给出**两个**上限"
                            "（90 与 120）⇒ 本表把它们**分开存**，⛔ 不合成为一个")
    try:
        ga = rp.drs()["gut_absorb"]
        cap, alt = rp.cho_absorb_cap_g_per_h, rp.cho_absorb_alt_cap_g_per_h
        e0, e45, e90, e120 = ga.e(0.0), ga.e(45.0), ga.e(90.0), ga.e(120.0)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((ga.d_sat == cap) and (ga.e_max == cap) and (alt > cap) and (alt == PUB_JNUTR_ALT)
            and (e0 == 0.0) and (abs(e45 - 45.0) <= 1e-12) and (abs(e90 - 90.0) <= 1e-12)
            and (e120 == e90))
    s = (f"cap={cap} alt={alt} d_sat={ga.d_sat} e_max={ga.e_max} ; "
         f"e(0)={e0:.3f} e(45)={e45:.3f} e(90)={e90:.3f} e(120)={e120:.3f} "
         f"(slug below the ceiling = 1:1)")
    if legs:
        return _ok(sid, name, src, tier, f"d_sat={ga.d_sat} alt={alt} (kept apart)",
                   "J Nutr 2026 逐字：ACSM 2016 建议 '<=90 g/h'；同文又说"
                   "'could increase from 90 to 120 g/h'", "两个上限分开存 + 1:1 斜率",
                   s + "  ⭐ 这条断言的是**形状**，⛔ 不是“哪个上限对”：天花板以下吸收"
                       "**恰好 1:1**（e(45)=45），天花板处**恰好**饱和（e(90)=90=e_max），"
                       "再往上**一点都不多吸收**（e(120)=90）。"
                       "⚠ 90 与 120 是**同一个源的同一段话**里的两个数（旧口径 vs"
                       "『可能上升』）—— 本包把它俩都留下、⛔ 不取中。"
                       "⚠ 吸收不是“吃进去”，`gut_absorb` 是 ABSORB 通道；"
                       "A3 的 `glucose_available_g` **没有进餐时刻**这个参数 ⇒ "
                       "比赛日早餐的时间表在本包里**未建模**（见 README §8）。")
    return _bad(sid, name, src, tier,
                f"d_sat={ga.d_sat} cap={cap} alt={alt} e(120)={e120:.3f}",
                "J Nutr 2026 逐字：ACSM 2016 建议 '<=90 g/h'；同文又说"
                "'could increase from 90 to 120 g/h'", "两个上限分开存 + 1:1 斜率",
                s + "  => 天花板与那个数脱钩，或两个上限被混成了一个。")


# ======================================================================
# R11 -- 计划 vs 实测摄入的短缺比例在两个项目上一致            REPRO
# ======================================================================
def r11_planned_vs_actual_cho_shortfall_matches(rp: "R.RaceParams") -> FactResult:
    sid, name = "R11", "the_planned_vs_actual_CHO_shortfall_matches_across_two_projects"
    tier, src = "REPRO", PUB_EJSS2025_SRC + "（马拉松与骑行的**两个**短缺比例独立给出）"
    try:
        sf_m = (rp.cho_target_g_per_h - rp.cho_actual_g_per_h) / rp.cho_target_g_per_h
        sf_c = (PUB_EJSS_CYC_TGT - PUB_EJSS_CYC_ACT) / PUB_EJSS_CYC_TGT
        gap = abs(sf_m - sf_c)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    # ⚠ 方向腿（both > 0 = 实际**低于**计划）与带宽腿（两侧都落在论文那句话的 ±5pp 内）
    #   必须**同时**成立：只留带宽腿的话，一个 +0.16 / -0.16 的错符号组合也能过。
    ok = ((sf_m > 0.0) and (sf_c > 0.0)
          and (PUB_EJSS_SHORT_LO <= sf_m <= PUB_EJSS_SHORT_HI)
          and (PUB_EJSS_SHORT_LO <= sf_c <= PUB_EJSS_SHORT_HI) and (gap <= 0.01))
    s = (f"marathon: planned={rp.cho_target_g_per_h} actual={rp.cho_actual_g_per_h} "
         f"shortfall={sf_m:+.6f} ({100 * sf_m:+.2f}%) ; cyclist: "
         f"planned={PUB_EJSS_CYC_TGT} actual={PUB_EJSS_CYC_ACT} shortfall={sf_c:+.6f} "
         f"({100 * sf_c:+.2f}%) ; |gap|={gap:.6f}")
    if ok:
        return _ok(sid, name, src, tier, f"shortfall {100 * sf_m:.2f}% vs {100 * sf_c:.2f}%",
                   "EJSS 2025 逐字：'proportionally, the shortfall was similar (~16%-17%) "
                   "in both groups'",
                   "两侧都 > 0（实际低于计划）且都落在 [11.5%, 21.5%]，且 |gap| <= 0.01",
                   s + "  ⭐ 这是把论文那句**比例相似**落成一个可判等式："
                       "两个项目各自的短缺**都是正数**（实际 < 计划）且**都落在 "
                       "[11.5%, 21.5%] 内**，且**彼此相差 ≤ 1 个百分点**。"
                       "⚠ 符号口径 = (planned - actual)/planned（正数）；论文把它写成 "
                       "'~16%-17% shortfall'，⛔ 不是 -16%。本 fact 用的是"
                       "**两个项目各自的均值**，⛔ 不是全样本均值（后者 31.7 vs 38.0 "
                       "= 16.6%，与马拉松的 16.2% 也接近，但那是**另一个口径** —— "
                       "口径必须与它要复现的那句话对齐）。")
    return _bad(sid, name, src, tier,
                f"shortfall m={sf_m:+.6f} c={sf_c:+.6f} gap={gap:.6f}",
                "EJSS 2025 逐字：'proportionally, the shortfall was similar (~16%-17%) "
                "in both groups'",
                "两侧都 > 0（实际低于计划）且都落在 [11.5%, 21.5%]，且 |gap| <= 0.01",
                s + "  => 短缺比例不再一致（或某一侧变成 0/负，即实际**高于**计划）。")


# ======================================================================
# R12 -- 糖原节省的饱和点**声明**等于 A3 的氧化速率               CONFORM
# ======================================================================
def r12_fuel_sparing_saturation_is_tied_to_A3_oxidation(rp: "R.RaceParams") -> FactResult:
    sid, name = "R12", "the_fuel_sparing_saturation_is_tied_to_A3_oxidation_RATE"
    tier, src = "CONFORM", (PUB_A3 + " ：`cho_ox_rate_g_per_min`（默认 3.0 = 180 g/h）；"
                            "本模型把它**声明**成 fuel_sparing 的饱和点")
    try:
        fs = rp.drs()["fuel_sparing"]
        ox = rp.base.cho_ox_rate_g_per_min
        e0, ehalf, efull, eover = fs.e(0.0), fs.e(0.5 * ox), fs.e(ox), fs.e(2.0 * ox)
        decl, readers = _source_reader_scan(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "model_race_tactics.py"),
            "cho_ox_rate_g_per_min")
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((fs.d_sat == ox) and (fs.e_max == 1.0) and (e0 == 0.0) and (ehalf == 0.5)
            and (efull == 1.0) and (eover == 1.0) and (fs.channel == "ENERGY"))
    s = (f"d_sat={fs.d_sat:.4f} == A3 cho_ox_rate={ox:.4f} g/min ({ox * 60:.1f} g/h) ; "
         f"e(0)={e0:.3f} e(ox/2)={ehalf:.5f} e(ox)={efull:.5f} e(2ox)={eover:.5f} ; "
         f"channel={fs.channel} ; 源码中该 token: 声明处={decl} 读取处={readers}")
    if legs:
        return _ok(sid, name, src, tier, f"d_sat={fs.d_sat} == {ox} g/min",
                   "A3 的 `cho_ox_rate_g_per_min` = 3.0 g/min（= 180 g/h）",
                   "恰好相等（两侧都必须成立）",
                   s + "  ⭐ 这条把『摄入追平氧化 ⇒ 糖原赤字不再增长』落成一个**可判等式**："
                       "饱和点**恰好**等于 A3 的氧化速率，且比例口径在两端都夹住"
                       "（0 ⇒ 0，氧化速率 ⇒ 恰好 1，超过 ⇒ 仍是 1）。"
                       "⚠⚠ **这条 tie 住在【断言】里，⛔ 不住在【代码】里**："
                       "`DOSE_RESPONSES['fuel_sparing'].d_sat` 是一个**字面量 3.0**，"
                       f"模型**没有**读 `M.Params.cho_ox_rate_g_per_min`"
                       f"（实测：该 token 在模型源码里的**读取处 = {readers}**）。"
                       "⇒ 本条的作用是**钉住这个声明**：任何一边被改动而另一边没跟着改，"
                       "它会红。要让它**结构上**成立，得把 `d_sat` 改成从 base 读"
                       "（那属于改模型，⛔ 不在本包范围）。")
    return _bad(sid, name, src, tier,
                f"d_sat={fs.d_sat:.4f} vs ox={ox:.4f} e(ox)={efull:.5f}",
                "A3 的 `cho_ox_rate_g_per_min` = 3.0 g/min（= 180 g/h）",
                "恰好相等（两侧都必须成立）",
                s + "  => 饱和点与 A3 的氧化速率脱钩（或者比例口径不再被两端夹住）。")


# ======================================================================
# R13 -- 热身赛是**单日尖峰**，且与"等总量摊开"可判地区别     REPRO
# ======================================================================
def r13_tuneup_is_a_single_day_spike_not_a_rescaled_week(rp: "R.RaceParams") -> FactResult:
    sid, name = "R13", "a_tuneup_race_is_ONE_day_spike_and_differs_from_an_equal_load_spread"
    tier, src = "REPRO", (PUB_A3 + " 的 `impulse_response`（tau1/tau2 双指数）；"
                          "⭐ 判别量是**同总量**下的形状差异（⛔ 不是总量差异）")
    try:
        loads = M.synthetic_history()
        n = len(loads)
        day = rp.tuneup_day_index(n)
        tr = R.op_tuneup(loads, day, rp.tuneup_load)
        changed = sum(1 for i in range(n) if abs(tr.load_out[i] - loads[i]) > 1e-12)
        same_elsewhere = all(abs(tr.load_out[i] - loads[i]) <= 1e-12
                             for i in range(n) if i != day)
        tail_ok = (tr.atl[day] > tr.atl[day + 5] > tr.atl[-1])
        decel_ok = (tr.atl[day] - tr.atl[-1]) >= 0.05 * rp.tuneup_load
        # ⭐ 同**总量**的对照臂：把同一剂量摊在 W 天窗口上（**用模型自己的算子**串起来，
        #    ⛔ 不另写一个加负荷的公式；`op_scale` 只允许 a<=1 ⇒ 它不是这条路）。
        W = 7
        half = W // 2
        add = rp.tuneup_load / W
        cur = list(loads)
        # ⚠⚠ `day` 必须**从循环里排除**：`op_tuneup` 是 `out[day] += add` 的**纯加法**算子，
        #    若窗口含 day 再在循环后补一次，对照臂就变成 8 天 = 8*add ≠ 7*add
        #    ⇒ 「同总量」这条腿当场变假（实测 sum-diff = 21.43 = 恰好一天剂量）。
        win = [i for i in range(day - half, day + half + 1) if i != day]
        for i in win:
            cur = R.op_tuneup(cur, i, add).load_out
        spread = R.op_tuneup(cur, day, add)
        n_spread = sum(1 for i in range(n) if abs(spread.load_out[i] - loads[i]) > 1e-12)
        tot_eq = abs(sum(tr.load_out) - sum(spread.load_out))
        r_ctl = tr.ctl[-1] / spread.ctl[-1]
        r_atl = tr.atl[day] / spread.atl[day]
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((changed == 1) and same_elsewhere and tail_ok and decel_ok
            and (n_spread == W) and (tot_eq <= 1e-6) and (0.98 <= r_ctl <= 1.02)
            and (r_atl >= 1.02))
    s = (f"n_days={n} day={day} changed={changed} same_elsewhere={same_elsewhere} ; "
         f"ATL[day]={tr.atl[day]:.4f} ATL[day+5]={tr.atl[day + 5]:.4f} ATL[-1]={tr.atl[-1]:.4f} "
         f"decel={tr.atl[day] - tr.atl[-1]:.4f} ; equal-total spread W={W} add/day={add:.6f} "
         f"n_changed={n_spread} sum-diff={tot_eq:.2e} ; "
         f"CTL[-1] spike={tr.ctl[-1]:.6f} spread={spread.ctl[-1]:.6f} ratio={r_ctl:.6f} ; "
         f"ATL[day] spike={tr.atl[day]:.4f} spread={spread.atl[day]:.4f} ratio={r_atl:.6f}")
    if legs:
        return _ok(sid, name, src, tier,
                   f"changed=1 day ; equal-total: CTL ratio={r_ctl:.4f} "
                   f"but peak-ATL ratio={r_atl:.4f}",
                   "A3 的 impulse_response 是**线性**的 ⇒ 两个算子的差别**只**来自"
                   "『那 150 AU 放在一天还是七天』", "恰好 1 天 + 尾部单调 + "
                   "同总量(<=1e-6) + CTL band [0.98,1.02] + 峰值 ATL >= 1.02",
                   s + "  ⭐ 六条腿：①**恰好一天**被改、其余逐位不变（Ω_U 的定义）；"
                       "②急性余波**单调衰减**（ATL[day] > ATL[day+5] > ATL[-1]）；"
                       "③衰减**没有塌成 0**（仍在 5% 剂量之上）；"
                       "④对照臂改了**恰好 W=7 天**且**总负荷相等**（diff ≤ 1e-6）—— "
                       "⭐ 『同总量』是**量出来的**，⛔ 不是嘴上说的；"
                       "⑤**赛前 CTL 几乎不变**（比值落在 [0.98, 1.02]，实测 0.999962 "
                       "= 差 0.004%）；"
                       "⑥**而尖峰那天 ATL 严格更高**（≥1.02，实测 1.089146 = 差 8.9%）。"
                       "⚠ ⑤⑥ 合起来才是“热身赛是**形状**问题”的可判形态："
                       "拿“尖峰 vs 什么都不做”比（不同总量）只能得出“有热身赛就有负荷”"
                       "这句**恒真**的话（准则 16）。"
                       "⚠⚠ **同总量下差别**只**落在急性通道上**：慢通道（CTL）差 0.004%，"
                       "急性通道（ATL）差 8.9% —— 本包**如实记下**这个量级："
                       "一场热身赛与『把同样负荷摊成一周』在 `impulse_response` 里"
                       "**分不开的是 CTL、分得开的是 ATL**"
                       "⇒ ⭐ 它的作用**主要不在这条负荷通路上**，而在 R14 那条 "
                       "PERF 剂量-响应上。谁要拿本模型论证“热身赛在负荷上很特殊”，"
                       "这两个数就是反证。"
                       "⚠⚠ **实测订正（2026-10-16）**：本条对照臂原先多算了一天负荷"
                       "（`op_tuneup` 是纯加法，窗口含 day 又补一次 ⇒ 8 天），"
                       "当时读到的 0.99532 / 1.06189 是**坏臂上的数**；"
                       "`tot_eq ≤ 1e-6` 这条腿正是**抓出它**的那条"
                       "（坏臂 sum-diff = 2.14e+01 = 恰好一天剂量）。")
    return _bad(sid, name, src, tier,
                f"changed={changed} tail={tail_ok} tot_eq={tot_eq:.1e} "
                f"r_ctl={r_ctl:.6f} r_atl={r_atl:.6f}",
                "A3 的 impulse_response 是**线性**的 ⇒ 差别只来自『放在一天还是七天』",
                "恰好 1 天 + 尾部单调 + 同总量(<=1e-6) + CTL band + 峰值 ATL >= 1.02",
                s + "  => 尖峰不再是单日 / 尾部不再衰减 / 总负荷不再相等 / "
                    "或两个算子在 CTL 与峰值 ATL 上**分不开**。")


# ======================================================================
# R14 -- 热身赛剂量-响应：**本轮的预测**，⛔ 无文献值           PRED
# ======================================================================
def r14_tuneup_dose_response_is_predicted_not_measured(rp: "R.RaceParams") -> FactResult:
    sid, name = "R14", "the_tuneup_dose_response_is_a_PREDICTION_with_no_literature_value"
    tier, src = "PRED", (PUB_A4 + " 的 L5/L8 意义上的“外部负荷 ⇒ 表现”映射；"
                         "⚠⚠ **本轮外部检索没有找到『热身赛剂量-响应』的一手研究**"
                         "（见 README §8）⇒ 该曲线的形状与幅度都**只是本模型的预测**")
    try:
        tg = rp.drs()["tuneup_gain"]
        e0, e05, e1, e15, e2 = (tg.e(0.0), tg.e(0.5), tg.e(float(rp.n_tuneup)),
                                tg.e(1.5), tg.e(2.0))
        e_ref = tg.e(float(rp.n_tuneup))
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((e0 == 0.0) and (e05 == 0.0) and (0.0 < e_ref <= tg.e_max) and (e15 == tg.e_max)
            and (e2 == tg.e_max) and (tg.channel == "PERF")
            and (tg.thr_prov == "PRED") and (tg.sat_prov == "PRED"))
    s = (f"n_tuneup={rp.n_tuneup} d_min={tg.d_min} d_sat={tg.d_sat} e_max={tg.e_max} "
         f"thr_prov={tg.thr_prov} sat_prov={tg.sat_prov} ; e(0)={e0:.5f} e(0.5)={e05:.5f} "
         f"e(n)={e_ref:.5f} e(1.5)={e15:.5f} e(2)={e2:.5f}")
    if legs:
        return _ok(sid, name, src, tier, f"e(n_tuneup={rp.n_tuneup})={e_ref:.5f}",
                   "-（PRED：⛔ 无文献值）", "两端 + 单调",
                   s + "  ⭐ **两端都夹住**：阈值处恰好 0（`e(0.5)=0`）、饱和处恰好 e_max；"
                       "且**参考剂量落在阈值之上**（否则这条 fact 只是“效应恒为 0”的"
                       "同义句）。⚠ `thr_prov`/`sat_prov` **逐字都是 PRED** —— "
                       "这是本条**自称不可当文献引用**的机器可读标记。")
    return _bad(sid, name, src, tier, f"e(n_tuneup={rp.n_tuneup})={e_ref:.5f} e(0)={e0:.5f}",
                "-（PRED：⛔ 无文献值）", "两端 + 单调",
                s + "  => 参考剂量不再产生效应，或阈值/饱和两端没被夹住。")


# ======================================================================
# R15 -- 比赛日的两个杠杆走在**两条不同通道**上（且早餐时刻未接线）  PRED
# ======================================================================
def r15_raceday_levers_use_two_channels_and_mealtime_is_unwired(rp: "R.RaceParams") -> FactResult:
    sid, name = "R15", "raceday_levers_ride_TWO_channels_while_the_meal_clock_is_UNWIRED"
    tier, src = "PRED", (PUB_A3 + " 的 ENERGY/PERF 通道划分；⚠ 咖啡因与热身的**幅度**都"
                         "是 PRED（本包未为它们单独取一手 meta，见 README §8）；"
                         "⭐ 「早餐时刻未接线」是**实测 + 静态扫描**两条通路")
    try:
        d = rp.drs()
        wc, cf = d["warmup_cost"], d["caffeine_gain"]
        w_ref, c_sat = wc.e(rp.warmup_min), cf.e(cf.d_sat)
        # —— 惰性探测器：对**别的**事实的 sim 签名（排除本条）——
        meals = [1.0, 3.0, 5.0]
        meal_sigs = {_sim_signature(R.dataclasses.replace(rp, raceday_meal_h=m), sid)
                     for m in meals}
        ctrl_sig = _sim_signature(R.dataclasses.replace(rp, cho_target_g_per_h=30.0), sid)
        base_sig = _sim_signature(rp, sid)
        ctrl_seen = ctrl_sig != base_sig
        decl, readers = _source_reader_scan(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "model_race_tactics.py"),
            "raceday_meal_h")
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((wc.channel == "ENERGY") and (cf.channel == "PERF") and (wc.channel != cf.channel)
            and (wc.polarity == -1) and (cf.polarity == +1) and (w_ref > 0.0)
            and (wc.e(wc.d_min) == 0.0) and (cf.e(cf.d_min) == 0.0)
            and (abs(c_sat - cf.e_max) <= 1e-15)
            and (len(meal_sigs) == 1) and (readers == 0) and ctrl_seen)
    s = (f"warmup(channel={wc.channel}, polarity={wc.polarity}) e({rp.warmup_min})={w_ref:.5f} "
         f"e(d_min={wc.d_min})={wc.e(wc.d_min):.5f} ; "
         f"caffeine(channel={cf.channel}, polarity={cf.polarity}) e(d_min={cf.d_min})="
         f"{cf.e(cf.d_min):.5f} e(d_sat={cf.d_sat})={c_sat:.5f} ; "
         f"raceday_meal_h in {meals} -> distinct sim-signatures: {len(meal_sigs)}/1 ; "
         f"positive control (cho_target=30) seen: {ctrl_seen} ; "
         f"src decl={decl} readers={readers}")
    if legs:
        return _ok(sid, name, src, tier,
                   f"2 channels (ENERGY/PERF) ; meal clock: 0 readers",
                   "-（PRED：⛔ 无文献值；'未接线'是一条**实测的缺口**）",
                   "通道不同 + 两端夹住 + 探测器的**阳性对照**",
                   s + "  ⭐ 四条腿：①热身走 **ENERGY**（它是**代价**，polarity=−1 = 越多越坏）、"
                       "咖啡因走 **PERF**（polarity=+1）—— **两条通道不同**，故它们在"
                       "模型里**不可互相替代**；②两条的阈值处**恰好 0**、咖啡因在饱和处"
                       "**恰好 e_max**；③⚠ **早餐时刻 `raceday_meal_h` 是未接线的**："
                       "把 1/3/5 小时三个取值喂进去，**别的全部事实的 sim 文本一模一样**"
                       f"（distinct={len(meal_sigs)}），且**源码里读取处 = {readers}** "
                       "（静态第二通路）；④⭐ 但③这个“看不见”的结论**必须先证明探测器有眼**："
                       "拿一个**已接线**的旋钮（`cho_target_g_per_h`）喂同一个探测器，"
                       f"它**必须**看见变化（实测 seen={ctrl_seen}）。"
                       "⚠ 这条 fact 的**作用域**是**本包 21 条事实的 sim 文本**这个观测面 —— "
                       "⛔ 它**不是**在说“早餐时刻不重要”，而是在说"
                       "**本包没有为它建通道**（A3 的 `glucose_available_g` 也没有进餐时刻"
                       "参数 ⇒ 缺口在 A3 层，见 README §8）。")
    return _bad(sid, name, src, tier,
                f"warmup_ch={wc.channel} caffeine_ch={cf.channel} "
                f"meal_sigs={len(meal_sigs)} readers={readers} ctrl={ctrl_seen}",
                "-（PRED：⛔ 无文献值；'未接线'是一条**实测的缺口**）",
                "通道不同 + 两端夹住 + 探测器的**阳性对照**",
                s + "  => 两个杠杆塌到同一条通道，或'早餐时刻未接线'这个结论的"
                    "**探测器本身**失效（阳性对照没看见已知接线的那条）。")


# ======================================================================
# R16 -- 经验贝叶斯收缩：**两侧**都必须落在先验与总体之间        REPRO
# ======================================================================
def r16_eb_shrinkage_is_two_sided_and_partial(rp: "R.RaceParams") -> FactResult:
    sid, name = "R16", "eb_shrinkage_is_TWO_SIDED_and_sits_strictly_between_the_two_anchors"
    tier, src = "REPRO", (PUB_A4_L8 + " ; " + PUB_BMCSMR2016_SRC +
                          "（后者逐字：只用**既往比赛**的模型 MSE 228/208 优于 Riegel 381）")
    try:
        lp_lo = [math.log(200.0), math.log(198.0)]
        lp_hi = [math.log(206.0), math.log(208.0)]
        pop = math.log(205.0)
        w = len(lp_lo) / (len(lp_lo) + rp.sig2_race / rp.tau2_race)
        w_num = R.eb_weight_numeric(lp_lo, pop, rp.tau2_race, rp.sig2_race)
        p_lo = R.eb_marathon_prediction(lp_lo, pop, rp.tau2_race, rp.sig2_race)
        p_hi = R.eb_marathon_prediction(lp_hi, pop, rp.tau2_race, rp.sig2_race)
        m_lo, m_hi = sum(lp_lo) / len(lp_lo), sum(lp_hi) / len(lp_hi)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((abs(w - w_num) <= 1e-12) and (0.0 < w < 1.0) and (0.2 <= w <= 0.5)
            and (m_lo < p_lo < pop) and (pop < p_hi < m_hi))
    s = (f"tau2={rp.tau2_race} sig2={rp.sig2_race} ; w={w:.9f} w_numeric={w_num:.9f} ; "
         f"prior-mean {m_lo:.6f} -> pred {p_lo:.6f} -> pop {pop:.6f} ; "
         f"prior-mean {m_hi:.6f} -> pred {p_hi:.6f} -> pop {pop:.6f}")
    if legs:
        return _ok(sid, name, src, tier, f"w={w:.6f} (=2/(2+sig2/tau2))",
                   "A4 L8：个体化先验向总体收缩；BMC 2016：用既往比赛优于 Riegel",
                   "1e-12（闭式 vs 数值）+ 两条严格夹逼 + w in [0.2, 0.5]",
                   s + "  ⭐ 四条腿：①**闭式与数值两条通路**一致到 1e-12（准则 32："
                       "⛔ 不许用“两处各自算”去**预测**它们相等）；②③**两侧**夹逼 —— "
                       "先验均值低于总体时 `prior < pred < pop`，高于时 `pop < pred < prior`"
                       "（⛔ 只断言一侧对另一个方向是**失明**的，准则 05）；"
                       "④⭐ `w ∈ [0.2, 0.5]` 是**两向**的：它同时排除“完全信个体”与"
                       "“**完全信总体**”两个退化 ⇒ 「收缩是**部分的**」这句话才算被量到。")
    return _bad(sid, name, src, tier,
                f"w={w:.9f} lo:{p_lo:.6f} hi:{p_hi:.6f}",
                "A4 L8：个体化先验向总体收缩；BMC 2016：用既往比赛优于 Riegel",
                "1e-12（闭式 vs 数值）+ 两条严格夹逼 + w in [0.2, 0.5]",
                s + "  => 收缩塌到某一端（全信个体 / 全信总体），或只剩一侧夹逼。")


# ======================================================================
# R17 -- Riegel 与 Daniels 在**同一个参照**上恰好相交 = 一条限制   LIMIT
# ======================================================================
def r17_riegel_and_daniels_cross_at_the_reference(rp: "R.RaceParams") -> FactResult:
    sid, name = "R17", "riegel_and_daniels_agree_ONLY_near_this_reference_point"
    tier, src = "LIMIT", (PUB_A3 + " 的 `riegel_time` 与 `daniels_time_for_vdot`；"
                          "BMC 2016 逐字：Riegel 在半马以内**标定良好**、全马**低估**至少 10 min")
    retires = ("若有人把 Daniels 的 `pct_scale`（速度依赖标定）接进来、或给 Riegel 的 k "
               "加上距离依赖，使两条曲线**不再**在 k≈1.06 附近相交 —— 本条会红。")
    try:
        vdot = R.vdot_from_half(rp.ref_half_min)
        t_rie = R.riegel_from_half(rp.ref_half_min, rp.riegel_k)
        t_dan = M.daniels_time_for_vdot(vdot, 42.195)
        diff = t_rie - t_dan
        d_lo = (R.riegel_from_half(rp.ref_half_min, 1.00)
                - M.daniels_time_for_vdot(vdot, 42.195))
        d_hi = (R.riegel_from_half(rp.ref_half_min, 1.15)
                - M.daniels_time_for_vdot(vdot, 42.195))
        d_slow = (R.riegel_from_half(120.0, rp.riegel_k)
                  - M.daniels_time_for_vdot(R.vdot_from_half(120.0), 42.195))
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((abs(diff) <= 0.05) and (d_lo < 0.0) and (d_hi > 0.0) and (abs(d_slow) > 0.05))
    s = (f"ref_half={rp.ref_half_min} VDOT={vdot:.4f} ; Riegel(k={rp.riegel_k})={t_rie:.4f} "
         f"Daniels={t_dan:.4f} diff={diff:+.6f} min ; k=1.00 diff={d_lo:+.6f} "
         f"k=1.15 diff={d_hi:+.6f} ; ref=120 diff={d_slow:+.6f}")
    if legs:
        return _ok(sid, name, src, tier, f"|diff|={abs(diff):.6f} min at the same reference",
                   "两条曲线在 k=1.06 的同一参照上**相交**（差值 < 3 s）",
                   "<= 0.05 min；两端符号相反；换参照即失效",
                   s + "  ⚠ **这是一条限制（LIMIT），⛔ 不是一个复现**："
                       "Riegel 与 Daniels 在**一个参照成绩**上差不到 3 秒，但那是"
                       "**恰好相交**，换 k 就分道扬镳（k=1.00 ⇒ Riegel 快 7.52 min；"
                       "k=1.15 ⇒ 慢 11.77 min；把参照换成 120 min 的半马 ⇒ 差 2.45 min）。"
                       "⇒ 『两个模型一致』这句话**只在这个参照点成立**，"
                       "⛔ 不能推广成“两个预测模型等价”。"
                       "⚠ 另一条已量到的限制：`vdot_from_half` 的二分括号是 [20, 90]，"
                       "半马 ≈ 200 min 时返回值**恰等于**下界 20.0（撞界，未诊断）—— "
                       "本包**不**在那种参照下用它。")
    return _bad(sid, name, src, tier,
                f"diff={diff:+.6f} d_lo={d_lo:+.6f} d_hi={d_hi:+.6f}",
                "两条曲线在 k=1.06 的同一参照上**相交**（差值 < 3 s）",
                "<= 0.05 min；两端符号相反；换参照即失效",
                s + "  => 两条曲线在本参照上不再相交（或换 k 也不分开 ⇒ 那说明它们"
                    "其实是同一条曲线，本条 LIMIT 的措辞就该改）。", retires)


# ======================================================================
# R18 -- 那 10 分钟是一个**总体**偏置，不是一个模型-模型差       CALIB
# ======================================================================
def r18_the_ten_minute_bias_is_a_population_term(rp: "R.RaceParams") -> FactResult:
    sid, name = "R18", "the_ten_minute_riegel_bias_is_a_POPULATION_term_used_as_a_CALIB_anchor"
    tier, src = "CALIB", (PUB_BMCSMR2016_SRC + " ；⚠ 本表把这个发表值当**标定锚**"
                          "（已披露 ⇒ 该条**不承重**）")
    try:
        bias = rp.riegel_marathon_bias_min
        t_rie = R.riegel_from_half(rp.ref_half_min, rp.riegel_k)
        t_cor = t_rie + bias
        r1 = math.sqrt(PUB_BMCSMR_MSE_RIEGEL / PUB_BMCSMR_MSE_1)
        r2 = math.sqrt(PUB_BMCSMR_MSE_RIEGEL / PUB_BMCSMR_MSE_2)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((bias == PUB_BMCSMR_MIN_BIAS) and (abs((t_cor - t_rie) - bias) <= 1e-12)
            and (r1 > 1.15) and (r2 > 1.15) and (r2 > r1)
            and (PUB_SMIO_ACC_RIEGEL < PUB_SMIO_ACC_ULTRASIGNUP < PUB_SMIO_ACC_LSTM)
            and (N_PREDICT_MODELS_IMPLEMENTED == 2))
    s = (f"bias={bias} min (published floor {PUB_BMCSMR_MIN_BIAS}) ; "
         f"Riegel={t_rie:.4f} -> corrected={t_cor:.4f} (delta={t_cor - t_rie:+.4f}) ; "
         f"RMSE ratios vs MSE 381/228={r1:.6f} 381/208={r2:.6f} ; "
         f"SMIO2024 accuracy Riegel/UltraSignup/LSTM = "
         f"{PUB_SMIO_ACC_RIEGEL}/{PUB_SMIO_ACC_ULTRASIGNUP}/{PUB_SMIO_ACC_LSTM} "
         f"(implemented in this package: {N_PREDICT_MODELS_IMPLEMENTED} of 3)")
    if legs:
        return _ok(sid, name, src, tier,
                   f"bias={bias} min ; RMSE ratios {r1:.4f} / {r2:.4f}",
                   "BMC 2016 逐字：'giving times at least 10 min too fast for half of "
                   "runners'；MSE 381 vs 228 vs 208", "恰好等于锚 + 两个比值 > 1.15",
                   s + "  ⭐ 这条**是 CLAIB 锚，⛔ 不是复现**：那 10 分钟是**半程选手**的"
                       "中位偏置（“for half of runners”），本模型把它当**加法修正**用"
                       "（`t + bias`），并在字段里**披露**了这一点。"
                       "两个 RMSE 比值（1.2927 / 1.3534）> 1.15 说明该文报的"
                       "『Riegel 更差』**不是**一个四舍五入的噪声。"
                       "⚠ `SMIO2024` 那条也**只是登记**（80%/87.5%/90.4%），"
                       "本包**没有**实现 UltraSignup 或 LSTM —— 它在 sim 里出现"
                       "是为了让“本包只有两个预测模型”这句话**看得见**。")
    return _bad(sid, name, src, tier,
                f"bias={bias} ratios={r1:.6f}/{r2:.6f}",
                "BMC 2016 逐字：'giving times at least 10 min too fast for half of "
                "runners'；MSE 381 vs 228 vs 208", "恰好等于锚 + 两个比值 > 1.15",
                s + "  => 标定锚被改动（那它就不再是发表值），或该文报的差不再成立。")


# ======================================================================
# R19 -- 冲刺时刻是一个**距离阈值**，而固定计划被严格支配       REPRO
# ======================================================================
def r19_kick_timing_is_a_distance_threshold_rule(rp: "R.RaceParams") -> FactResult:
    sid, name = "R19", "the_kick_commitment_is_a_DISTANCE_THRESHOLD_rule_and_a_fixed_plan_loses"
    tier, src = "REPRO", (PUB_A4_L10 + "（最优停时）；模型侧：状态 = (剩余段数, 剩余能量档)，"
                          "动作 = {常规, 承诺 kick}（**不可逆**）")
    try:
        thr = R.kick_thresholds(rp.kick_n_seg, rp.kick_e_bins, 1.0, rp.kick_speed_mult,
                                rp.cost_gamma, rp.cost_c0)
        vals = [(e, m) for e, m in sorted(thr.items()) if m is not None]
        mono = all(vals[i][1] <= vals[i + 1][1] for i in range(len(vals) - 1))
        V = R.kick_dp(rp.kick_n_seg, rp.kick_e_bins, 1.0, rp.kick_speed_mult,
                      rp.cost_gamma, rp.cost_c0)
        dom = R.fixed_kick_is_dominated(V, rp.kick_n_seg, rp.kick_e_bins, 1.0,
                                        rp.kick_speed_mult, rp.cost_gamma, rp.cost_c0,
                                        rp.kick_fixed_rule_at)
        n_states = rp.kick_n_seg * (rp.kick_e_bins + 1)
        last_m = vals[-1][1]
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((len(vals) > 0) and mono and (dom > 0) and (last_m == rp.kick_n_seg)
            and (len(vals) < rp.kick_e_bins + 1))
    s = (f"n_seg={rp.kick_n_seg} e_bins={rp.kick_e_bins} mult={rp.kick_speed_mult} ; "
         f"n_thresholds={len(vals)}/{rp.kick_e_bins + 1} mono={mono} first={vals[0]} "
         f"last={vals[-1]} ; fixed rule at {rp.kick_fixed_rule_at} loses in "
         f"{dom}/{n_states} states")
    if legs:
        return _ok(sid, name, src, tier,
                   f"threshold rule ; fixed plan loses in {dom}/{n_states} states",
                   "A4 L10：最优停时 ⇒ 策略是**状态依赖**的（⛔ 不是固定距离计划）",
                   "单调不减 + dom>0 + 满能量处阈值 == n_seg（两向）",
                   s + "  ⭐ 四条腿：①存在阈值**且随剩余能量单调不减**（“能量越多越晚决定”）；"
                       "②固定计划『还剩 N 段时 kick』在**严格占优**意义下输掉 ≥1 个状态；"
                       "③⭐ **满能量处的阈值恰好等于总段数**（能量够就**立刻**承诺）—— "
                       "这条是**两向**的：把能量档压到 4、或把 c0 抬到 1.0、"
                       "或把 γ 抬到 30，这个等式**都会红**（已实测）；"
                       "④低谷能量档**没有**阈值（`len(vals) < e_bins+1`）⇒ "
                       "『能量不够就不该 kick』这句话被量到，⛔ 不是留白。")
    return _bad(sid, name, src, tier,
                f"n_thr={len(vals)} mono={mono} dom={dom} last_m={last_m}",
                "A4 L10：最优停时 ⇒ 策略是**状态依赖**的（⛔ 不是固定距离计划）",
                "单调不减 + dom>0 + 满能量处阈值 == n_seg（两向）",
                s + "  => 阈值策略不成立，或固定计划不再被支配。")


# ======================================================================
# R20 -- 两篇论文反解出的**代价指数** γ 自洽（且锚是两者的中点）  REPRO
# ======================================================================
def r20_cost_exponent_cross_checks_across_two_papers(rp: "R.RaceParams") -> FactResult:
    sid, name = "R20", "the_cost_exponent_gamma_recovered_from_the_two_papers_agrees"
    tier, src = "REPRO", (PUB_JBIOMECH2021_SRC + " ; " + PUB_SBIOMECH2024_SRC +
                          " ；模型侧：`gamma = -ln(1-e)/ln(1+x)`（幂律经济性 ⇒ 速度）")
    try:
        ga = R.gamma_from_econ_speed(rp.econ_gain_a, rp.vel_gain_a)
        gb = R.gamma_from_econ_speed(rp.econ_gain_b, rp.vel_gain_b)
        mid = 0.5 * (ga + gb)
        rel = abs(ga - gb) / mid
        within = abs(mid - rp.cost_gamma) <= 1e-3
        in_range = (1.0 <= ga <= 3.0) and (1.0 <= gb <= 3.0)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = in_range and (rel <= rp.gamma_cross_tol) and (rel > 0.0) and within
    s = (f"gamma_a={ga:.6f} gamma_b={gb:.6f} rel={rel:.6f} tol={rp.gamma_cross_tol} "
         f"; mean={mid:.8f} cost_gamma={rp.cost_gamma} |diff|={abs(mid - rp.cost_gamma):.8f}")
    if legs:
        return _ok(sid, name, src, tier, f"rel={rel:.6f} <= {rp.gamma_cross_tol}",
                   "两篇 CFD 论文各自报『经济性提升 x% ⇒ 速度提升 y%』",
                   "rel <= tol，且两边落在 [1,3]",
                   s + "  ⭐ 这不是“抄一个 γ”，是**从两个独立源反解再交叉核对**："
                       "两篇各自给出 (e, x) 一对数 ⇒ 反解出 γ_a=1.566754 与 γ_b=1.574025，"
                       f"相对差 {100 * rel:.3f}%（容差 {100 * rp.gamma_cross_tol:.1f}%），"
                       "且**两者的中点** = `cost_gamma`（差 2.9e-4 ≤ 1e-3）⇒ "
                       "模型里那个 γ 是**这两个源的共识**，⛔ 不是拟合出来的自由参数。"
                       "⚠ 第 ③ 条 `rel > 0`（两篇**不是同一个数**）：若它们恰好相等，"
                       "那说明本包把同一篇的两个数当成了两篇（准则 02 的“两次抄写”病）。")
    return _bad(sid, name, src, tier,
                f"ga={ga:.6f} gb={gb:.6f} rel={rel:.6f} within={within}",
                "两篇 CFD 论文各自报『经济性提升 x% ⇒ 速度提升 y%』",
                "rel <= tol，且两边落在 [1,3]",
                s + "  => 两个源不再自洽（或容差被改到咬不住）。")


# ======================================================================
# R21 -- 变异惩罚对**倾角符号**不可见 = 一条已量化的限制         LIMIT
# ======================================================================
def r21_the_variability_penalty_is_sign_blind(rp: "R.RaceParams") -> FactResult:
    sid, name = "R21", "the_variability_penalty_cannot_see_the_SIGN_of_the_tilt"
    tier, src = "LIMIT", (PUB_PLOS2026_SRC + " ；模型侧：TIME 通道只吃一个**标量 CV**"
                          "（= 段间离散度），⛔ 不区分“前快”还是“后快”")
    retires = ("若有人把 TIME 通道改成 `|tau|` 之外的形式（例如对**正**分割额外加罚、"
               "或对前快后慢给一个不对称惩罚），使 `e(-cv) != 0` —— 本条会红。")
    try:
        seg = R.flat_segments(rp.n_seg)
        v = R.optim_with_early_penalty(seg, rp.cost_gamma, rp.cost_c0, rp.race_budget,
                                       rp.cost_early_penalty)
        tilt = R.tilt_of_profile(v)
        cv = _cv_of_profile(v)
        dr = rp.drs()["pace_var_penalty"]
        p_pos, p_neg, p_zero = dr.e(cv), dr.e(-cv), dr.e(0.0)
        mults = R.early_penalty_mults(rp.n_seg, rp.cost_early_penalty)
        t_opt = R.profile_time(seg, v)
        vu = _uniform_speed_for_budget(seg, mults, rp)
        t_u = R.profile_time(seg, [vu] * rp.n_seg)
        gross = t_u / t_opt - 1.0
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    legs = ((tilt > 0.0) and (p_pos > 0.0) and (p_neg == 0.0) and (p_zero == 0.0)
            and (p_pos > gross))
    s = (f"tilt={tilt:+.6f} cv={cv:.6f} ; e(+cv)={p_pos:.8f} e(-cv)={p_neg:.8f} "
         f"e(0)={p_zero:.8f} ; gross={100 * gross:+.6f}% pen={100 * p_pos:+.6f}%")
    if legs:
        return _ok(sid, name, src, tier,
                   f"e(+cv)={p_pos:.6f} vs e(-cv)={p_neg:.6f} (sign-blind)",
                   "-（LIMIT：本条量化的是**本模型的能力边界**）",
                   "正侧严格 > 0；负侧与 0 侧**恰好** 0",
                   s + "  ⚠ **这是一条限制**：TIME 通道的输入是一个**标量 CV**，"
                       "故它把“均匀地快一点/慢一点”与“**忽快忽慢**”区分开，"
                       "却**看不见倾角符号**：`e(-cv)` 恰好 0、`e(0)` 恰好 0，"
                       "⇒ 一个“前慢后快”的欠冲剖面与一个完全匀速的剖面在**这条通道上**"
                       "代价相同（它们只在 ENERGY 通道上不同，因为早段更贵的机制在那里）。"
                       "⭐ 这不是 bug 的辩解，是**可测的边界**：喂养一个 **−0.25** 的早段"
                       "惩罚（=正分割）⇒ 最优剖面的倾斜**翻成负的**，而 `e(-cv)` 仍是 0 ⇒ "
                       "本 fact 的第 ① 条腿会红（它断言参考场景下最优是**负**分割）。")
    return _bad(sid, name, src, tier,
                f"tilt={tilt:+.6f} e(+cv)={p_pos:.8f} e(-cv)={p_neg:.8f}",
                "-（LIMIT：本条量化的是**本模型的能力边界**）",
                "正侧严格 > 0；负侧与 0 侧**恰好** 0",
                s + "  => 惩罚不再是“只看幅度”，或参考场景的最优不再是负分割。", retires)


# ======================================================================
FACTS = [
    r01_even_split_optimal_on_homogeneous_segments,
    r02_early_cost_moves_the_optimum_toward_negative_split,
    r03_own_variability_penalty_dominates_the_tilt_gain,
    r04_grade_asymmetry_lives_on_cost_and_flips_on_speed,
    r05_draft_position_profile_has_an_interior_max,
    r06_two_papers_imply_different_aero_fractions,
    r07_time_savings_are_commensurable_only_after_backsolving,
    r08_lead_follow_game_has_no_symmetric_pure_equilibrium,
    r09_exante_cooperation_strictly_beats_the_equilibrium,
    r10_cho_ceiling_is_a_moving_target_kept_as_two_numbers,
    r11_planned_vs_actual_cho_shortfall_matches,
    r12_fuel_sparing_saturation_is_tied_to_A3_oxidation,
    r13_tuneup_is_a_single_day_spike_not_a_rescaled_week,
    r14_tuneup_dose_response_is_predicted_not_measured,
    r15_raceday_levers_use_two_channels_and_mealtime_is_unwired,
    r16_eb_shrinkage_is_two_sided_and_partial,
    r17_riegel_and_daniels_cross_at_the_reference,
    r18_the_ten_minute_bias_is_a_population_term,
    r19_kick_timing_is_a_distance_threshold_rule,
    r20_cost_exponent_cross_checks_across_two_papers,
    r21_the_variability_penalty_is_sign_blind,
]

FACT_ID = {fn(R.RaceParams()).id: fn for fn in FACTS}


# ======================================================================
# 喂靶：每条 fact 的**具名坏输入**
#   只许扰动**模型输入**，不许扰动**期望值**（PUB_* 常数是期望，改了就是假红）。
#   ⚠ 每一条都**必须**让本条事实变红（run_race_tactics.selftest 逐条检查）：
#     喂不红的坏输入 = 一条假的自证。
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict]] = {
    "R1":  [{"course_grade_pct": 0.0},                   # 平坦 => 非匀速腿红
            {"race_budget": 8.0},                        # 低于最低能量剖面 => ERROR
            {"cost_c0": 10.0}],                          # 同上（预算按 42.195 算的）
    "R2":  [{"cost_early_penalty": 0.0},                 # 倾斜恰好 0
            {"cost_early_penalty": -0.25}],              # 倾斜翻负
    "R3":  [{"cost_early_penalty": 0.0},                 # 增益 0 => 惩罚不再"主导"
            {"drs_override": {"pace_var_penalty": {"d_min": 0.05}}},   # 惩罚被阈值吃掉
            {"drs_override": {"pace_var_penalty": {"e_max": 0.0}}}],   # ERROR（校验）
    "R4":  [{"grade_coef_b": 0.0},                       # 凸性项没了 => 代价不对称腿红
            {"grade_coef_a": 0.0},                       # 一次项没了 => 符号腿+翻转腿红
            {"grade_coef_a": -5.405},                    # 符号反了
            {"grade_vcap": 1.0}],                        # 下坡锁死 => 净代价越过上界
    "R5":  [{"draft_gain": 0.0},                         # 剖面全 0 => 内部极大消失
            {"draft_side_penalty": 0.0},                 # 侧向不再有害
            {"draft_positions": 1}],                     # 编队只有 1 人
    "R6":  [{"aero_frac_hi": 0.06},                      # 带收缩 => 隐含占比跑出带
            {"aero_frac_lo": 0.05},
            {"econ_gain_a": 0.06},                       # 两篇的顺序翻转
            {"drag_red_b": 0.30},
            {"drag_red_a": 0.30},
            {"drs_override": {"draft_gain": {"e_max": 0.0395}}}],   # 锚被换成两篇的均值
    "R7":  [{"vel_gain_a": 0.02131},                     # 顺序翻转（3e-5 级扰动就够）
            {"time_save_a_s": 208.0, "time_save_b_s": 154.0},       # 两篇对调
            {"vel_gain_b": 0.035},                       # 第二篇的速度增益被改 => 顺序翻转
            {"vel_gain_a": 0.0}],                        # ERROR（越界）
    "R8":  [{"draft_side_penalty": 0.0},                 # (F,F) 进均衡集
            {"draft_gain": 0.0},                         # (L,F) 的不对称消失
            {"draft_side_penalty": 0.2}],                # ERROR（并排格不可行）
    "R9":  [{"draft_gain": 0.0}],                        # 合作收益恰好 0
    # ⚠ 原先这里还有一条 `{draft_side_penalty: 0.0}`（"均衡集变大 => 收益口径变"）——
    #   实测它 **PASS**（合作收益 0.219583 AU 仍严格为正）⇒ 它不是本条的坏输入。
    #   ⭐ 它的正解不是删掉、而是**搬去 NOOP_INPUTS**：它对 R9 是无关扰动（R9 保持绿），
    #   却**真的**动了 R8 的均衡集 ⇒ 它还顺便当了 R9 的"扰动是真的"物证。
    "R10": [{"cho_absorb_cap_g_per_h": 120.0},           # 两个上限相撞
            {"cho_absorb_alt_cap_g_per_h": 90.0},
            {"drs_override": {"gut_absorb": {"d_sat": 105.0}}}],     # 天花板与那个数脱钩
    "R11": [{"cho_actual_g_per_h": 25.9},                # 短缺 0
            {"cho_target_g_per_h": 21.7},
            {"cho_target_g_per_h": 0.0}],                # ERROR（除零）
    "R12": [{"cho_ox_rate_g_per_min": 1.0},              # A3 的氧化速率被改 => tie 断
            {"drs_override": {"fuel_sparing": {"d_sat": 6.0}}}],
    "R13": [{"tuneup_load": 0.0},                        # 一天都没改 => 尖峰消失
            {"tuneup_days_before": 200}],                # ERROR（序列装不下）
    "R14": [{"n_tuneup": 0},                             # 剂量落到阈值下
            {"drs_override": {"tuneup_gain": {"d_min": 1.0}}}],      # 剂量 1 处为 0
    "R15": [{"drs_override": {"warmup_cost": {"polarity": 1}}},
            {"drs_override": {"caffeine_gain": {"polarity": -1}}},
            {"warmup_min": 5.0},                         # 剂量落在阈值上 => 效应 0
            {"drs_override": {"warmup_cost": {"d_min": 100.0}}}],    # ERROR（校验）
    "R16": [{"tau2_race": 1e9},                          # 完全信个体 => w -> 1
            {"sig2_race": 1e9},                          # 完全信总体 => w -> 0
            {"sig2_race": 0.0}],                         # ERROR
    "R17": [{"riegel_k": 1.0},                           # 两条曲线分开 7.5 min
            {"riegel_k": 1.15},
            {"ref_half_min": 120.0},                     # 换参照也分开
            {"ref_half_min": 70.0}],
    "R18": [{"riegel_marathon_bias_min": 5.0},           # 标定锚被改
            {"riegel_marathon_bias_min": 0.0},
            {"riegel_marathon_bias_min": -10.0}],
    "R19": [{"kick_e_bins": 4},                          # 满能量处阈值 != n_seg
            {"cost_c0": 1.0},
            {"cost_gamma": 30.0},
            {"kick_n_seg": 2},
            {"kick_speed_mult": 1.0}],                   # ERROR（mult 必须 > 1）
    "R20": [{"gamma_cross_tol": 0.001},                  # 容差咬不住
            {"econ_gain_b": 0.035},                      # 两篇变成同一篇
            {"vel_gain_a": 0.046},
            {"vel_gain_a": 0.0}],                        # ERROR
    "R21": [{"drs_override": {"pace_var_penalty": {"d_min": 0.05}}},  # 惩罚被吃掉
            {"cost_early_penalty": -0.25}],              # 最优倾斜翻负
}

SELFTEST_MUST_FAIL = set(BAD_INPUTS)

# ⭐ 条数**下界**：`FACTS_FLOOR = 21`（= 本包实测条数）。
#   ⛔ 不加下界的计数闸塌到 1 也全绿 —— 而 `21/21 PASS` 里的 21 是 `len(FACTS)`
#   （**相对量**）：某条 fact 若被**条件性静默移除**（从 `FACTS` 里拿掉而不抛异常），
#   就会打成 `20/20 PASS` **仍然全绿**。⇒ 条数本身必须是一条**会红的断言**。
#   形状照 `ext/recovery/facts_recovery.py:624` 与 `ext/medicine/run_medicine.py:50`。
#   ⚠ 边界：构造失败会**抛** ⇒ 走 rc=2（"没跑"），本下界**只**覆盖「条件性静默移除」这一种。
FACTS_FLOOR = 21


def apply_override(base: "R.RaceParams", override: Dict) -> "R.RaceParams":
    """只改**模型输入**：`M.Params` 的字段与 `RaceParams` 自己的字段；不动期望常数。

    未知键**抛异常**（不静默忽略 —— 一个被忽略的喂靶键会让该 fact 假绿）。
    ⚠⚠ **同名键两侧都写**：`SHADOWED_KEYS` 里的键**同时**是 `M.Params` 与 `RaceParams`
      的字段。2026-10-16 实伤：原先的分支顺序是「先查 M.Params」，于是
      `{riegel_k: 1.0}` **落到了 `base.riegel_k`**，而 R17 读的是 `rp.riegel_k`
      ⇒ 这条喂靶是**空动作**，而它在 selftest 里**打印 PASS**（假绿）。
      ⭐ 这类键的危险在于三样常规检查**全部通过**：键名真实、覆盖字典合法、
      跑完还是 PASS —— 只有「读回核」才发现它根本没被改。
      ⇒ 本函数改成**两侧都写**；`run_race_tactics.check_coverage` 另有一行把它**打印出来**。
    """
    bd = {f: getattr(base.base, f) for f in base.base.__dataclass_fields__}
    rd = {f: getattr(base, f) for f in base.__dataclass_fields__ if f != "base"}
    for k, v in override.items():
        in_b, in_r = k in bd, k in rd
        if in_b and in_r:
            bd[k] = v
            rd[k] = v
        elif in_b:
            bd[k] = v
        elif in_r:
            rd[k] = v
        else:
            raise KeyError(f"apply_override: {k!r} 既不是 M.Params 也不是 RaceParams 的字段"
                           f" —— 喂靶键不许被静默忽略")
    return R.RaceParams(base=M.Params(**bd), **rd)


# ⚠ 同时是 M.Params 与 RaceParams 字段的键名（两侧都写：见 apply_override 的说明）。
#   这张表**故意写死并打印**（run_race_tactics.check_coverage 会核对它与实际的交集相等）：
#   一个**没被列进来**的同名键会静默回到"空喂靶"那种假绿。
SHADOWED_KEYS = ("riegel_k",)

# ⚠ **容器**字段（它自己是 RaceParams 的字段，但不是一个旋钮）：
#   `drs_override` 是 `drs()` 的覆盖机制 —— `dose_responses(**self.drs_override)`。
#   ⭐ 它的"覆盖"**恰好等于它子键的覆盖**（`run_race_tactics.check_coverage` 另有
#     一条独立的检查：每个子键必须解析到真实存在的 DoseResponse 字段）。
#   ⛔ 如果不把这一条写成**数据**，那么一个**打错的**容器名会静默地把某个真旋钮
#     排除在覆盖闸之外 —— 故本表被逐字核对（键必须是 RaceParams 的真实字段）。
CONTAINER_KNOBS = ("drs_override",)


# ======================================================================
# NOOP_INPUTS —— 每条事实的**无关扰动**（应当**保持绿**）
# ----------------------------------------------------------------------
# 为什么必须**非平凡**：若 no-op 写成 `{}`（空覆盖），它对该事实**恒等**
#   => 「保持绿」是**恒真**的，什么都没证到。
#   => 本表每一条都**必须真的动过某个量**：见 `control_audit` 的 `perturbation_real`
#     —— 它拿这条扰动去跑**全部**事实，要求**至少一条别的**事实的 `sim` 变了。
#       「无关」= 对**本事实**无关，不是对**模型**无关。
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "R1":  [{"cho_actual_g_per_h": 12.0}],               # 补给实测值 vs 匀速定理
    # ⚠ R2 的 no-op 原先写 `{warmup_min: 25.0}` —— 实测 `perturbation_real=False`：
    #   `warmup_min` 的默认值是 **15.0**，改成 25.0 虽然真的改了模型输入，
    #   但**没有任何事实的 sim 文本为它变**（R15 只在剂量恰好落到阈值时才红）
    #   ⇒ 「保持绿」是**空喂换来的恒真**（准则 06）。改用一条**看得见**的无关扰动。
    "R2":  [{"draft_positions": 3}],                     # 编队位次 vs 早段惩罚方向
    "R3":  [{"draft_positions": 3}],                     # 编队位次 vs 变异张力
    "R4":  [{"n_tuneup": 0}],                            # 热身场次 vs 坡度不对称
    "R5":  [{"grade_coef_a": 6.0}],                      # 坡度系数 vs 跟跑剖面
    "R6":  [{"kick_speed_mult": 1.1}],                   # 冲刺倍率 vs 气动占比
    "R7":  [{"n_tuneup": 2}],                            # 热身场次 vs 参照时长反解
    "R8":  [{"cho_actual_g_per_h": 30.0}],               # 补给实测值 vs 领跑博弈
    "R9":  [{"grade_vcap": 1.02},                        # 下坡上限 vs 合作收益
            {"draft_side_penalty": 0.0}],                # 从 BAD 搬来的（实测它 red 不了）
    "R10": [{"cho_target_g_per_h": 30.0}],               # 计划摄入 vs 吸收天花板
    "R11": [{"cho_absorb_cap_g_per_h": 100.0}],          # 吸收天花板 vs 短缺比例
    "R12": [{"draft_positions": 3}],                     # 编队位次 vs 糖原节省饱和
    "R13": [{"race_distance_km": 40.0}],                 # 赛程长度 vs 热身赛尖峰
    "R14": [{"cho_actual_g_per_h": 12.0}],               # 补给实测值 vs 热身赛剂量
    "R15": [{"tau2_race": 0.0015}],                      # 个体方差 vs 比赛日通道
    "R16": [{"grade_coef_b": 6.0}],                      # 坡度凸性 vs 收缩权重
    "R17": [{"riegel_marathon_bias_min": 12.0}],         # 偏置锚 vs 两模型相交
    "R18": [{"time_save_b_s": 200.0}],                   # 省秒数 vs 标定锚
    "R19": [{"n_seg": 6}],                               # 分段数 vs 冲刺阈值
    "R20": [{"kick_fixed_rule_at": 10}],                 # 固定冲刺规则 vs 代价指数
    "R21": [{"draft_gain": 0.05}],                       # 跟跑增益 vs 符号盲
}

RED_STATUSES = ("FAIL", "ERROR", "SKIP")      # 与 run_race_tactics.RED 同一把尺子


# ======================================================================
# 接线普查（⛔ 读代码 ≠ 接线；量的是**运行期**它有没有出现在被消费的输出里）
# ======================================================================
def _override_keys(ov: Dict) -> List[str]:
    """一个覆盖字典动到了哪几个旋钮名（`drs_override` 展开成 `子键.字段`）。"""
    keys: List[str] = []
    for k in ov:
        if k == "drs_override":
            for sub, kv in (ov[k] or {}).items():
                for kk in kv:
                    keys.append(f"{sub}.{kk}")
        else:
            keys.append(k)
    return keys


def wiring_audit(rp: Optional["R.RaceParams"] = None) -> Dict[str, Dict[str, int]]:
    """每个旋钮的**运行期**接线物证：喂过它之后，
      ①本事实**变红**了（= 那条断言真的看见了它），或
      ②**某条事实的 sim 变了**（= 它真的进了被消费的输出）。
    ⛔ **不许用静态扫描当这条判据** —— 2026-10-16 实测的自满足：
      `_source_reader_scan(facts_path, "raceday_meal_h")` 报 **readers=1**，
      而那一处**就是 `UNMODELLED_KNOBS` 表里逐字写着这个键名的那一行**
      ⇒ 豁免声明**自己**喂饱了「有人读它」的判据 ⇒ 那道闸**自己满足自己**。
      ⭐ 判据：一个守卫的出口若能被「它要拦的那张声明」本身满足，它就永不触发。
    """
    base_rp = rp or R.RaceParams()
    base_sig = _sim_signature(base_rp)
    out: Dict[str, Dict[str, int]] = {}

    def bump(k: str, field: str) -> None:
        d = out.setdefault(k, {"n_fixture": 0, "n_red": 0, "n_witness": 0})
        d[field] += 1

    for fid, lst in BAD_INPUTS.items():
        for ov in lst:
            keys = _override_keys(ov)
            r = _safe_run(fid, apply_override(base_rp, ov))
            red = r.status in RED_STATUSES
            for k in keys:
                bump(k, "n_fixture")
                if red:
                    bump(k, "n_red")
    for fid, lst in NOOP_INPUTS.items():
        for ov in lst:
            keys = _override_keys(ov)
            changed = (_sim_signature(apply_override(base_rp, ov)) != base_sig)
            for k in keys:
                bump(k, "n_fixture")
                if changed:
                    bump(k, "n_witness")
    return out


# ======================================================================
# UNMODELLED_KNOBS —— **诚实的缺口表**（旋钮存在，但本包没有任何事实读它）
# ----------------------------------------------------------------------
# ⚠ 为什么必须有这张表（准则 13/27 的同族）：一条覆盖闸若只问「这个旋钮被喂过吗」，
#   那么**把一个旋钮写成常量**与**把它接进模型**在闸看来是一样的 ——
#   缺的注释不会自己喊。所以覆盖闸被拆成**两条**：
#     ① 每个旋钮必须**被某个喂靶动过**（BAD ∪ NOOP）；
#     ② 动过它的那条喂靶必须**真的改变了某个事实的 sim**（运行期签名，⛔ 不是读代码），
#        或者它被**逐字列在本表里**并写上「为什么它不接线也合法」。
#   ⇒ ⭐ 「没接线」这件事从此是**一条被打印出来的记录**，⛔ 不是一个沉默的默认。
UNMODELLED_KNOBS: Dict[str, str] = {
    "raceday_meal_h": (
        "比赛日最后一餐距发枪的小时数。⛔ 本包**没有任何事实读它**："
        "两条独立通路都为零 —— ①运行期：把它依次取 {1,3,5} 跑全部 21 条事实，"
        "**零条**的 sim 变化（R15 的惰性探测器，含阳性对照：同一台探测器拿 "
        "`cho_target_g_per_h=30.0` 喂进去**确实**变了 ≥1 条 ⇒ 探测器有眼）；"
        "②静态：在 model_race_tactics.py 里该 token 的出现处 = **1**（就是它的声明行），"
        "读取处 = **0**。⭐ 它留在 `RaceParams` 里的理由是**接口**："
        "比赛日流程（D11 的 group）迟早要用它，删掉会让那个 group 少一个落点；"
        "⚠ 而只要它还是常量，'早餐时刻影响成绩'这句话在本模型里就是**未被建模**的。"),
}


@dataclass
class FactControl:
    """一条事实的双向负控记录（落成**字段**，不只在散文里说）。"""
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
        # 三个条件**同时**成立才算这条事实被自证：
        #     能红（且至少一条是**强红** FAIL，不是只靠构造层 ERROR）
        #     无关扰动下能绿
        #     那条扰动**确实动过某个量**（不是空喂 => 「能绿」不是恒真）
        return self.reddened and self.noop_ok and self.perturbation_real


def _run_all(rp: "R.RaceParams") -> Dict[str, FactResult]:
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


def _safe_run(fid: str, rp: "R.RaceParams") -> FactResult:
    fn = FACT_ID[fid]
    try:
        return fn(rp)
    except Exception as exc:                              # noqa: BLE001
        return FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                          f"raised: {exc!r}")


def control_audit(rp: Optional["R.RaceParams"] = None) -> List[FactControl]:
    """逐条事实跑**双向**负控。返回记录，不改任何模型行为。

    方向 1（坏输入 => 必须红）：每条事实的 `BAD_INPUTS`
    方向 2（无关扰动 => 必须绿）：每条事实的 `NOOP_INPUTS`
    附加物证（perturbation_real）：把 no-op 扰动拿到**全部**事实下跑一遍，
      要求 >=1 条**别的**事实的 `sim` 变了 => 证「保持绿」不是**空喂**换来的恒真。
    """
    rp = rp or R.RaceParams()
    base = _run_all(rp)
    recs: List[FactControl] = []
    for fn in FACTS:
        fid = fn(rp).id
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        st_bad = [_safe_run(fid, apply_override(R.RaceParams(), ov)).status for ov in bads]
        n_red = sum(1 for s in st_bad if s in RED_STATUSES)
        n_fail = sum(1 for s in st_bad if s == "FAIL")
        n_green = 0
        witnesses: List[str] = []
        for ov in noops:
            r_np = _safe_run(fid, apply_override(R.RaceParams(), ov))
            if r_np.status == "PASS":
                n_green += 1
            # —— 这条扰动**真的动过什么**吗？（拿它跑全部事实，看谁变了）
            # ⚠ 判据用**别的**事实当物证（排除本条自己）：若只有本条自己的 sim 变了，
            #   「无关扰动」这句话就没有被证明 —— 它只是「相关的扰动碰巧没让断言红」。
            cur = _run_all(apply_override(R.RaceParams(), ov))
            changed = [k for k in base
                       if k != fid and k in cur and cur[k].sim != base[k].sim]
            if changed:
                witnesses.append(";".join(sorted(changed)))
        reddened = (n_red >= 1 and n_fail >= 1)
        note = ""
        if n_red >= 1 and n_fail == 0:
            note = ("reddened=False：只靠构造层 ERROR 变红（喂靶**未走到断言**）"
                    "=> 不许写成 PASS")
        if not bads:
            note = (note + " ; " if note else "") + "无坏输入 = 从未被证明会红"
        if not noops:
            note = (note + " ; " if note else "") + "无无关扰动 = 「能红」可能是恒红"
        recs.append(FactControl(
            id=fid, bad_input_count=len(bads), reddened_count=n_red, fail_count=n_fail,
            noop_count=len(noops), noop_green_count=n_green,
            reddened=reddened,
            noop_ok=(len(noops) >= 1 and n_green == len(noops)),
            perturbation_real=bool(witnesses),
            witness=";".join(witnesses), note=note))
    return recs
