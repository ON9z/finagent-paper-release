"""
facts_periodization.py -- D0 目标与周期化 的**可证伪命题**（与 ext/recovery/facts_recovery.py 同形）。

每条 fact = (断言 | 一手期望或模型口径 | 容差 | **具名坏输入** | 双向负控)。

设计约束（与 ext/recovery 逐条相同）：
  * `PUB_*` 常数是**期望**，⛔ 不是模型输入 ⇒ 喂靶只许扰动**模型输入**（见 apply_override）。
  * 每条 fact 必须有 ≥1 个**具名坏输入**（准则 10：拿已知坏样本喂一遍，证明它真的会红）。
  * 每条 fact 必须有 ≥1 条**无关扰动**且在该扰动下**保持绿**（证它的红不是自动的）。
  * 那条无关扰动必须**真的动过某个量**（否则「保持绿」是恒等换来的恒真）。

本域的三条结构事实（它们是 README §动力学 的承重墙）：
 (A) A3 的核是**线性**的 ⇒ 比赛日读数 = <phi, w> ⇒ **仅靠日历结构**造不出「块周期 vs 线性」
     的差别 ⇒ 差别必须来自一条**非线性**通道（kappa 集中通道）。P1/P2 量它，P20 给排序。
 (B) 两条**独立**的负荷通道（量 / 强度）是「反序」能被表示出来的前提；反序**不是**把时间反过来，
     而是**量与强度的先后次序**。P3 是它的判别式（而且要求两个口径**符号相反**）。
 (C) 减量窗口在 <phi, w> 里的净权重是**负**的 ⇒ 「总量守恒」的口径下最优解是角点（P17），
     而一手处方是 2 周（P7）—— 这两个口径**不能同时**为真，本包把它写成一条 PRED。
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import model_periodization as P      # noqa: E402

M = P.M
DAYS = 168                           # 24 周 = 本域默认的宏观周期长度
TOTAL = 100.0                        # 归一化总负荷（AU）；跨模型可比的前提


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


def _skip(sid, name, source, tier, detail) -> FactResult:
    return FactResult(sid, name, source, tier, "SKIP", "-", "-", "-", detail)


# ======================================================================
# 发表值常数（⛔ 它们**不是**模型输入 —— 它们是**期望**，故不许出现在 PerParams 里）
# ⚠ 以下每一条都在 2026-10-16 用 Crossref / EuropePMC REST 逐条核过作者-标题-DOI-年
#   （wigolo 检索池坍缩期间的两条替代通路；见 README §检索通路状态）。
# ======================================================================
PUB_MOLMEN = ("Molmen KS, Ofsteng SJ, Ronnestad BR. 'Block periodization of endurance "
              "training - a systematic review and meta-analysis.' Open Access J Sports Med "
              "2019;10:145-160. doi:10.2147/OAJSM.S180408")
PUB_MOLMEN_SRC = (PUB_MOLMEN + " (逐字: 'a small favorable effect of BP compared to TRAD "
                  "regarding changes in VO2max (SMD 0.40; 95% CI 0.02, 0.79)' ; "
                  "同一摘要: 'mean PEDro score = 3.7/10')")
PUB_BOSQUET = ("Bosquet L, Montpetit J, Arvisais D, Mujika I. 'Effects of tapering on "
               "performance: a meta-analysis.' Med Sci Sports Exerc 2007;39(8):1358-1365. "
               "doi:10.1249/mss.0b013e31806010e0")
PUB_BOSQUET_SRC = (PUB_BOSQUET + " (逐字: 'a tapering intervention of 2-wk duration (overall "
                   "effect = 0.59 +/- 0.33, P < 0.001), where the training volume is "
                   "exponentially decreased by 41-60% (overall effect = 0.72 +/- 0.36, "
                   "P < 0.001), without any modification of either training intensity "
                   "(overall effect = 0.33 +/- 0.14, P < 0.001) or frequency "
                   "(overall effect = 0.35 +/- 0.17, P < 0.001)' )")
PUB_HELLARD = ("Hellard P, Scordia C, Avalos M, Mujika I, et al. 'Modelling of optimal "
               "training load patterns during the 11 weeks preceding major competition in "
               "elite swimmers.' Appl Physiol Nutr Metab 2017. doi:10.1139/apnm-2017-0180")
PUB_HELLARD_SRC = (PUB_HELLARD + " (逐字: 'Four training periods (meso-cycles) were defined: "
                   "the taper (weeks 1 to 2 before competition), short-term (weeks 3 to 5), "
                   "medium-term (weeks 6 to 8), and long-term (weeks 9 to 11)' ; 同一摘要: "
                   "'An increase in TTL during the medium- and long-term preparation "
                   "(6-11 weeks to competition) was associated with improved performance')")
PUB_STELLINGWERFF = ("Stellingwerff T. 'Case study: Nutrition and training periodization in "
                     "three elite marathon runners.' Int J Sport Nutr Exerc Metab "
                     "2012;22(5):392-400. doi:10.1123/ijsnem.22.5.392")
PUB_STELLINGWERFF_SRC = (PUB_STELLINGWERFF + " (逐字: 'Athletes averaged ~13 training sessions "
                         "per week for a total average training volume of 182 km/wk and peak "
                         "volume of 231 km/wk' ; 同一摘要: 'Weekly TRIMP peaked at 4,437 AU "
                         "(Wk 9), with a low of 1,887 AU (Wk 16) and an average of "
                         "3,082 +/- 646 AU' ; 同一摘要: 'Of the 606 total training sessions, "
                         "~74%, 11%, and 15% were completed at an intensity in Zone 1, "
                         "Zone 2 and Zone 3')")
PUB_REVERSE = ("Gonzalez-Rave JM, Gonzalez-Mohino F, Rodrigo-Carranza V, Pyne DB. "
               "'Reverse Periodization for Improving Sports Performance: A Systematic "
               "Review.' Sports Med Open 2022;8:56. doi:10.1186/s40798-022-00445-8")
PUB_REVERSE_SRC = (PUB_REVERSE + " (逐字: 'Reverse periodization was no more effective than "
                   "traditional periodization for improving sports performance' )")
PUB_DETRAIN = ("Barbieri A, Fuk A, Gallo G, Gotti D, Meloni A, La Torre A, Filipas L, "
               "Codella R. 'Cardiorespiratory and metabolic consequences of detraining "
               "in endurance athletes.' Front Physiol 2023;14:1334766 "
               "(PMID 38344385; PMCID PMC10853933). doi:10.3389/fphys.2023.1334766")
# ⭐ 一手的**定量**停训读数（本条原文逐字引 Houmard 1992 / Chen 2022）
PUB_DETRAIN_14D_LOSS = 0.047        # 14 d 完全停训 -> VO2max -4.7%（一手）
PUB_DETRAIN_15D_LOSS = 0.037        # 15 d 完全停训 -> VO2max -3.7%（一手，Chen 2022）
# ⚠ 口径: 一手是 VO2max 保留率, 本模型是 CTL 保留率 -- 两个不同的量
PUB_DETRAIN_CALIBER = "VO2max(一手) vs CTL(模型) -- 跨口径, ⛔ 不是模型误差"
PUB_DETRAIN_SRC = (PUB_DETRAIN + " (逐字, 全文逐字核过 2026-10-16: 'In a group of distance "
                   "runners, 14 days of training cessation, caused -4.7% losses when "
                   "compared with the training state (Houmard et al., 1992); similar results "
                   "were observed after 15 days of total stop (-3.7%) (Chen et al., 2022)'; "
                   "同文自己的分界逐字: 'Short-term; when the period of stopping or reducing "
                   "training is less than or equal to 4 weeks; Long-term; ... longer than "
                   "4 weeks' (依 Mujika & Padilla 2000) ) ; "
                   # ⭐ 2026-10-16 追加：同一问题的**第二份一手**与它相反（见 README §6.3）
                   "⚠ 一手冲突: Issurin 2008 'Block Periodization' Table 1.6 p.25 给出"
                   "有氧耐力残效窗 30 +/- 5 d（同表: 最大力量 30+/-5 / 无氧糖解 18+/-4 / "
                   "力量耐力 15+/-5 / 最大速度 5+/-3），即 '30 d 内不明显掉' —— "
                   "与 Barbieri 的 2 周读数方向相反 ⇒ 本条只取 Barbieri 一侧；"
                   "冲突本身未接线成 fact（做完判据见 README §6.3 第 1 条）")
PUB_KIELY = ("Kiely J. 'Periodization paradigms in the 21st century: evidence-led or "
             "tradition-driven?' Int J Sports Physiol Perform 2012;7(3):242-250. "
             "doi:10.1123/ijspp.7.3.242")

# ⭐ 一手值 -> 期望（⛔ 均为**外部**数，不是模型输出）
PUB_TRIMP_PEAK, PUB_TRIMP_MEAN, PUB_TRIMP_LOW = 4437.0, 3082.0, 1887.0
PUB_WK_AVG_KM, PUB_WK_PEAK_KM = 182.0, 231.0
PUB_SESS_WK = 13.0
PUB_ZONE1_SHARE = 0.74
PUB_CI_LOW_MOLMEN, PUB_CI_HIGH_MOLMEN = 0.02, 0.79
PUB_TAPER_VOL_LO, PUB_TAPER_VOL_HI = 0.40, 0.59      # 量降 41-60% ⇒ 保留 40-59%
PUB_HELLARD_TAPER = (0, 14)      # 赛前 1-2 周
PUB_HELLARD_SHORT = (14, 35)     # 3-5 周
PUB_HELLARD_MEDIUM = (35, 56)    # 6-8 周
PUB_HELLARD_LONG = (56, 77)      # 9-11 周


# ======================================================================
# 已知坏实现（**保留**下来，供相关的 fact 自证会红；⛔ 它们不是模型的活跃分支）
# ======================================================================
def _merged_channel_response(loads: Sequence[float], p: P.PerParams) -> Tuple[List[float], List[float]]:
    """⛔ 已知坏实现：两个通道**共用一个状态**（⇒ 衰减项被乘了两遍）。

    这是本文件的第一版写法。它在「两通道同参」时**不再**逐位等于 A3 ——
    P4 用它当**喂靶**，证明 P4 的断言真的会红（准则 10）。
    """
    n = len(loads)
    cv = av = 0.0
    ctl: List[float] = []
    atl: List[float] = []
    for i in range(n):
        w = float(loads[i])
        cv = cv + w / p.base.tau1 - cv / p.base.tau1
        cv = cv + w / p.base.tau1 - cv / p.base.tau1      # ⛔ 同一个状态上再衰减一次
        av = av + w / p.base.tau2 - av / p.base.tau2
        av = av + w / p.base.tau2 - av / p.base.tau2
        ctl.append(cv)
        atl.append(av)
    return ctl, atl


def _probe_kernel(days: int, tau1: float, tau2: float, probe_on: bool) -> List[float]:
    """⛔ 已知坏实现的核：把「只有比赛日当天的负荷算数」当模型（probe_on=True）。

    P5 拿它当喂靶：投影律在这条核下**必然**不成立 ⇒ 证 P5 的断言有区分力。
    """
    phi = P.kernel_weights(days, tau1, tau2)
    if not probe_on:
        return phi
    return [0.0] * (days - 1) + [phi[-1]]


# ======================================================================
# P1..P5 —— 形状/集中通道/反序/两条恒等式
# ======================================================================
def p1_block_vs_linear_shape_direction(pp: P.PerParams) -> FactResult:
    """P1 CONFORM：块周期 > 经典线性（**先看形状效应**，把集中通道摘掉）。

    ⭐ 为什么必须先把集中通道摘掉：核是线性的 ⇒ <phi, w_block> 与 <phi, w_lin> 的差
      只来自**形状**。若这一条在 g_conc=0 下都成立，那么「BP > TRAD」就不是
      「集中度」这一个旋钮买来的（P2 再单独量集中通道贡献多少）。
    """
    d = P.block_vs_traditional(DAYS, TOTAL, pp)
    sh, fu = d["d_shape_only"], d["d_full"]
    sim = f"d_shape={sh:.4f} d_full={fu:.4f}"
    src = (PUB_MOLMEN_SRC + " ; 模型侧口径: docs/marathon/sim/model.py 的 tau1=42/tau2=12"
           " (A3，未改) ; 本包的形状常数 blk_days/dip_days/dip_depth/real_days 是 PRED")
    tol = "方向 + 幅度 > 0.10 AU（一手值是 SMD，口径不同 ⇒ 只对方向与量级）"
    det = (f"d_shape_only={sh:.4f} (BLOCK {d['BLOCK_ATR_shape_only']:.4f} - "
           f"LINEAR {d['LINEAR_CLASSIC_shape_only']:.4f}) ; d_full={fu:.4f} ; "
           f"集中通道贡献 d_conc={d['d_concentration']:.4f}")
    ok = sh > 0.10 and fu > 0.10
    retires = ("当出现一份把 BP vs TRAD 的**同总负荷**（等 AU）对照做出来的研究，"
               "且结论为「无差别」时，本条应被重新判级（当前只对方向）")
    return (_ok("P1", "块周期 > 经典线性（形状效应，集中通道摘掉）", src, "CONFORM",
                sim, f"Mølmen 2019 SMD 0.40 (95%CI {PUB_CI_LOW_MOLMEN},{PUB_CI_HIGH_MOLMEN})",
                tol, det, retires) if ok else
            _bad("P1", "块周期 > 经典线性（形状效应，集中通道摘掉）", src, "CONFORM",
                 sim, "SMD 0.40", tol, det, retires))


def p2_concentration_channel_magnitude_band(pp: P.PerParams) -> FactResult:
    """P2 CALIB：集中通道的幅度落在**无一手值**的带里（0.05 < d_conc/d_shape < 3.0）。

    ⛔ 本条**不是**在验证一个文献值 —— 它是一个**量级闸**：一手只给了方向
      （BP meta 2019），幅度是本模型自己选的 g_conc=0.25。
      ⭐ 故它同时断言 kappa 的**值域**：`0 < kappa <= 1`。集中只可能**减少**形式，
        不可能凭空增加（若 kappa > 1，那条"集中"通道就在**放大**负荷，那是另一个模型）。
    """
    d = P.block_vs_traditional(DAYS, TOTAL, pp)
    sh, cc = d["d_shape_only"], d["d_concentration"]
    ratio = cc / sh if abs(sh) > 1e-12 else float("nan")
    ks = []
    for m in P.PERIOD_MODELS:
        ks.extend(pp.kappa(DAYS, m))
    kmin, kmax = min(ks), max(ks)
    sim = f"ratio={ratio:.3f} kmin={kmin:.3f} kmax={kmax:.3f}"
    src = (PUB_MOLMEN_SRC + " ; 幅度**无一手值** ⇒ g_conc=0.25 是 CALIB（本包自选）")
    tol = "0.05 < ratio < 3.0 且 0 < kappa <= 1（量级闸，⛔ 不是文献值对拍）"
    det = (f"d_conc={cc:.4f} / d_shape={sh:.4f} = {ratio:.3f} ; "
           f"kappa over {len(P.PERIOD_MODELS)} models: min={kmin:.4f} max={kmax:.4f}")
    ok = (0.05 < ratio < 3.0) and (kmin > 0.0) and (kmax <= 1.0)
    return (_ok("P2", "集中通道幅度带 + kappa 值域", src, "CALIB", sim,
                "无一手幅度值（只取方向）", tol, det) if ok else
            _bad("P2", "集中通道幅度带 + kappa 值域", src, "CALIB", sim,
                 "无一手幅度值", tol, det))


def p3_reverse_two_calibers_sign_flip(pp: P.PerParams) -> FactResult:
    """P3 LIMIT：反序 vs 传统在**两个口径下符号相反**（form 为正、fitness 为负）。

    ⭐ 这条是本域最诚实的一条：一手（Reverse SR 2022）逐字说反序**没有更有效**。
      本模型在同一条方案上：TSB 口径（形式）反序更好，CTL 口径（适应存量）传统更好。
      ⇒ 两个口径给出**相反**的胜者 ⇒ **口径本身**决定了结论，故判 LIMIT（⛔ 不下"反序有效"）。
    """
    rv = P.reverse_vs_traditional(DAYS, TOTAL, pp)
    df, dg = rv["d_form"], rv["d_fitness"]
    sim = f"d_form={df:.4f} d_fitness={dg:.4f}"
    src = PUB_REVERSE_SRC + (" ; 模型侧: 两通道 (量 tau=42/12, 强度 tau=28/8) 的**先后次序**"
                             "之差；反序不是时间反演（见 make_channels 的 front_loaded）")
    tol = "要求**符号相反**：d_form > 0.10 且 d_fitness < -0.05"
    det = (f"传统 form={rv['trad_form']:.4f} fitness={rv['trad_fitness']:.4f} ; "
           f"反序 form={rv['rev_form']:.4f} fitness={rv['rev_fitness']:.4f} ; "
           f"d_form={df:+.4f} d_fitness={dg:+.4f}")
    ok = df > 0.10 and dg < -0.05
    retires = ("当出现一份**同时**报 TSB/形式口径与成绩（或 CTL）口径的反序对照研究，"
               "且两口径的胜者一致时，本条应从 LIMIT 升为 CONFORM/LIMIT-反例")
    return (_ok("P3", "反序 vs 传统：两个口径符号相反", src, "LIMIT", sim,
                "'no more effective than traditional periodization'", tol, det, retires)
            if ok else
            _bad("P3", "反序 vs 传统：两个口径符号相反", src, "LIMIT", sim,
                 "'no more effective'", tol, det, retires))


def p4_two_channel_identity_a3(pp: P.PerParams) -> FactResult:
    """P4 REPRO：两通道同参时**逐位**等于 A3 的 impulse_response（真跑，⛔ 不是读 diff）。

    ⚠ 这条断言本身的形状：两条**不同实现**的通路 ——
       ① 本文件的两通道四状态递推（量/强度各一套）
       ② A3 的单通道 impulse_response（输入取 2x 那个序列，因为两路各吃一份）
      ⇒ 相等是**物理**结论（线性滤波可加），⛔ 不是「我抄了 A3 的公式」。
    ⭐ 喂靶是**保留的坏实现** `_merged_channel_response`（两通道共用一个状态）。
    """
    hist = [float(x) for x in M.synthetic_history()]      # A3 的唯一事实源，196 d
    n = len(hist)
    ref = M.impulse_response([2.0 * w for w in hist],
                             tau1=pp.base.tau1, tau2=pp.base.tau2)
    ref_ctl = [s.ctl for s in ref]
    ref_atl = [s.atl for s in ref]
    if pp.channel_fault:
        got_ctl, got_atl = _merged_channel_response(hist, pp)      # ⛔ 已知坏实现
        note = "已启用**已知坏实现** _merged_channel_response（两通道共用状态）"
    else:
        tr = P.multi_channel_response(hist, hist, pp, kappa=[1.0] * n,
                                      tau1_i=pp.base.tau1, tau2_i=pp.base.tau2,
                                      g_int=1.0, h_int=1.0)
        got_ctl, got_atl = tr.ctl, tr.atl
        note = "两条独立实现（本包四状态递推 vs A3 单通道）逐位对拍"
    scale = max(1.0, max(abs(x) for x in ref_ctl))
    d_ctl = max(abs(a - b) for a, b in zip(got_ctl, ref_ctl))
    d_atl = max(abs(a - b) for a, b in zip(got_atl, ref_atl))
    sim = f"dctl={d_ctl:.3e} datl={d_atl:.3e}"
    src = ("docs/marathon/sim/model.py impulse_response（A3，只读依赖）; "
           "n=196 天 synthetic_history(seed=7)")
    tol = "max|delta| <= 1e-9 x max(1,|ctl|)  逐位"
    det = (f"n={n} ; max|dctl|={d_ctl:.3e} max|datl|={d_atl:.3e} ; "
           f"末值 ctl={got_ctl[-1]:.6f} vs A3={ref_ctl[-1]:.6f} ; {note}")
    ok = d_ctl <= 1e-9 * scale and d_atl <= 1e-9 * scale
    return (_ok("P4", "两通道恒等式（同参 => 逐位等于 A3）", src, "REPRO", sim,
                "A3 自己的递推（逐位）", tol, det) if ok else
            _bad("P4", "两通道恒等式（同参 => 逐位等于 A3）", src, "REPRO", sim,
                 "A3 自己的递推", tol, det))


def p5_projection_law(pp: P.PerParams) -> FactResult:
    """P5 REPRO：<phi, w> == 前向积分的当日 (CTL - ATL) —— 投影律。

    ⭐ 这条是整个域的**结构性事实**：只要核是线性的，比赛日读数就是负荷序列的一个
      **线性泛函**。它把「什么方案更好」变成一个可算的内积（P7/P8/P9/P17 全靠它）。
    """
    w = P.make_plan("LINEAR_CLASSIC", DAYS, TOTAL, pp)
    phi = _probe_kernel(DAYS, pp.base.tau1, pp.base.tau2, pp.phi_probe >= 0)
    proj = sum(a * b for a, b in zip(phi, w))
    fwd = M.impulse_response(w, tau1=pp.base.tau1, tau2=pp.base.tau2)[-1]
    direct = fwd.ctl - fwd.atl
    diff = abs(proj - direct)
    scale = max(1.0, abs(direct))
    sim = f"proj={proj:.9f} diff={diff:.3e}"
    src = ("docs/marathon/sim/model.py impulse_response（前向积分）vs 本包的核函数 "
           "kernel_weights（闭式）；两条通路")
    tol = "|proj - direct| <= 1e-9 x max(1,|direct|)"
    det = (f"<phi,w>={proj:.9f} ; 前向积分 ctl-atl={direct:.9f} ; |差|={diff:.3e} ; "
           + ("⚠ 已启用**已知坏实现** _probe_kernel(probe_on=True)"
              if pp.phi_probe >= 0 else "两条通路均为本包的活跃实现"))
    ok = diff <= 1e-9 * scale
    return (_ok("P5", "投影律 <phi,w> == 前向积分", src, "REPRO", sim,
                "同一模型的两条独立通路", tol, det) if ok else
            _bad("P5", "投影律 <phi,w> == 前向积分", src, "REPRO", sim,
                 "同一模型的两条独立通路", tol, det))


# ======================================================================
# P6..P9 —— 减量时长 / 处方 / phi 的窗口结构
# ======================================================================
def p6_taper_duration_vs_bosquet(pp: P.PerParams) -> FactResult:
    """P6 LIMIT：模型自己的最优减量时长 T* 与一手的 2 周**不一致**（本包判 LIMIT）。

    ⚠ 口径：本条的 T* 在「**块负荷给定**、减量只是末端附加」的框架里扫出来
      （= A8REC 的那个框架），⛔ 不是「总量守恒」框架（那个在 P17，结论完全不同）。
    """
    best, curve = P.taper_timing_sweep(DAYS, TOTAL, pp)
    f_best = curve[best]
    f_14 = curve.get(14, float("nan"))
    rel = abs(f_14 - f_best) / max(1e-12, abs(f_best))
    sim = f"Tstar={best} rel_gap_14={rel:.4f}"
    src = (PUB_BOSQUET_SRC + " ; 框架: 块负荷给定 + 末端附加减量（ext/recovery 的同一框架）")
    tol = "14 <= T* <= 28（一手 2 周 = 14 d 的 +-2 周带内）；且 2 周处方与 T* 的相对差 <= 10%"
    det = (f"T*={best} d ; form(T*)={f_best:.5f} ; form(14)={f_14:.5f} ; "
           f"相对差={rel * 100:.2f}%")
    ok = 14 <= best <= 28 and rel <= 0.10
    retires = ("当一手出现「**同一总负荷**下减量时长对照」的实验（而不是附加式减量）时，"
               "本条的 T* 应换成那个口径重算")
    return (_ok("P6", "减量时长最优 T* vs 一手 2 周", src, "LIMIT", sim,
                "Bosquet 2007: 2 wk", tol, det, retires) if ok else
            _bad("P6", "减量时长最优 T* vs 一手 2 周", src, "LIMIT", sim,
                 "Bosquet 2007: 2 wk", tol, det, retires))


def p7_taper_prescription_triple(pp: P.PerParams) -> FactResult:
    """P7 CONFORM：本模型的减量处方 = 量降 41-60% 而**强度与频率不变**（一手三元组）。

    ⭐ 这条是「一手证据**逼着**模型改结构」的那一条：本包的第一版用**一个**减量因子，
      于是它在**结构上**表达不出这段摘要（量降/强度不降/频率不降三个自由度）。
      现在的 `taper_f_vol` / `taper_f_int` / `taper_f_freq` 三个常数就是那三个自由度。
    """
    pr = P.peak_prescription(pp)
    fv, fi, ff = pr["f_taper_vol"], pr["f_taper_int"], pr["f_taper_freq"]
    sim = f"f_vol={fv:.2f} f_int={fi:.2f} f_freq={ff:.2f}"
    src = PUB_BOSQUET_SRC
    tol = ("0.40 <= f_vol <= 0.59（量降 41-60%）且 f_int == 1.0 且 f_freq == 1.0"
           "（强度/频率**无修改**）")
    det = (f"模型处方: 量保留 {fv:.2f}（=> 降 {(1 - fv) * 100:.0f}%）; "
           f"强度保留 {fi:.2f}; 频率保留 {ff:.2f}; 窗长 {pr['T_taper_days']:.0f} d")
    ok = (PUB_TAPER_VOL_LO <= fv <= PUB_TAPER_VOL_HI) and fi == 1.0 and ff == 1.0
    return (_ok("P7", "减量处方三元组（量降 / 强度不变 / 频率不变）", src, "CONFORM", sim,
                "Bosquet 2007 逐字三元组", tol, det) if ok else
            _bad("P7", "减量处方三元组（量降 / 强度不变 / 频率不变）", src, "CONFORM", sim,
                 "Bosquet 2007 逐字三元组", tol, det))


def p8_phi_interior_max_in_medium_window(pp: P.PerParams) -> FactResult:
    """P8 CONFORM：phi 的**内点极大**（约 6 周）落在一手的 medium-term 窗（6-8 周）内。

    ⭐ 两个**独立**来源在这里会合：
      ① 解析式（本包自己推的）b* = 2 ln(t1/t2) / (1/t2 - 1/t1) = 42.09 d（t1=42/t2=12）
         —— 且它恰好是零点（21.05 d）的两倍，因为两个特征点由同一个比值 t1/t2 定出；
      ② Hellard 2017 逐字：'An increase in TTL during the medium- and long-term
         preparation (6-11 weeks to competition) was associated with improved performance'
      ⇒ 模型说「6 周前的负荷对比赛日形式的**正**贡献最大」，一手说「6-11 周加负荷与成绩
        改善相关」。两条**方向一致** —— 这是本域最硬的一条 CONFORM。
    """
    a_day, a_val = P.phi_argmax(DAYS, pp.base.tau1, pp.base.tau2)
    phi = P.kernel_weights(DAYS, pp.base.tau1, pp.base.tau2)
    num_day = DAYS - 1 - max(range(len(phi)), key=lambda i: phi[i])
    zero = P.phi_zero_crossing(pp.base.tau1, pp.base.tau2)
    sim = f"argmax={a_day} num={num_day} zero={zero:.2f}"
    src = PUB_HELLARD_SRC + (f" ; 解析式 b* = 2 ln(t1/t2)/(1/t2 - 1/t1)，t1={pp.base.tau1} "
                             f"t2={pp.base.tau2}（A3 的时间常数）")
    tol = ("|解析 - 数值| <= 3 d（网格离散）; 35 <= argmax <= 56 d（= 一手的 6-8 周窗）; "
           "14 <= 零点 <= 28 d")
    det = (f"解析 argmax={a_day} d (val={a_val:.6f}) ; 数值 argmax={num_day} d ; "
           f"零点={zero:.2f} d ; 窗口 medium=({PUB_HELLARD_MEDIUM[0]},{PUB_HELLARD_MEDIUM[1]}) d")
    ok = (abs(a_day - num_day) <= 3
          and PUB_HELLARD_MEDIUM[0] <= a_day <= PUB_HELLARD_MEDIUM[1]
          and 14 <= zero <= 28)
    return (_ok("P8", "phi 内点极大落在 medium-term 窗内 + 零点在 taper 窗边缘", src,
                "CONFORM", sim, "Hellard 2017: 6-8 周窗", tol, det) if ok else
            _bad("P8", "phi 内点极大落在 medium-term 窗内 + 零点在 taper 窗边缘", src,
                 "CONFORM", sim, "Hellard 2017: 6-8 周窗", tol, det))


def p9_residual_window_shares(pp: P.PerParams) -> FactResult:
    """P9 CONFORM：四个残效窗口在**加权记忆**里的份额排序与一手发现一致。

    ⭐ 窗口边界**逐字取自一手**（taper 1-2 / short 3-5 / medium 6-8 / long 9-11 周），
      ⛔ 不是本包自己划的（准则 29：判据的粒度不得粗于事实的粒度）。
    ⚠ 分母取 sum|phi|（sum(phi) 在稳态下约等于 0）⇒ 份额**可以**为负，而这不是病。
    """
    w = P.residual_windows(DAYS, pp.base.tau1, pp.base.tau2)
    t, s, m, lo = (w["taper(1-2wk)"], w["short(3-5wk)"],
                   w["medium(6-8wk)"], w["long(9-11wk)"])
    sim = f"taper={t:.4f} short={s:.4f} med={m:.4f} long={lo:.4f}"
    src = PUB_HELLARD_SRC + " ; 分母 = sum|phi|（见 window_share 的文档）"
    tol = ("taper < 0 且 short > 0 且 medium > short 且 medium > long 且 medium > 0 且 long > 0")
    det = (f"taper(1-2wk)={t:+.4f} short(3-5wk)={s:+.4f} medium(6-8wk)={m:+.4f} "
           f"long(9-11wk)={lo:+.4f} beyond(>11wk)={w['beyond(>11wk)']:+.4f}")
    ok = (t < 0) and (s > 0) and (m > s) and (m > lo) and (m > 0) and (lo > 0)
    return (_ok("P9", "残效窗口份额的排序（taper<0 · short>0 · medium 最大）", src,
                "CONFORM", sim, "Hellard 2017 的四个窗口 + 6-11 周正相关", tol, det)
            if ok else
            _bad("P9", "残效窗口份额的排序（taper<0 · short>0 · medium 最大）", src,
                 "CONFORM", sim, "Hellard 2017 的四个窗口", tol, det))


# ======================================================================
# P10..P12 —— 峰值周量 / 周课次 / 日程算术
# ======================================================================
def p10_peak_week_volume_band(pp: P.PerParams) -> FactResult:
    """P10 CONFORM：本模型处方的峰值周量落在一手的 [均值, 峰值] 区间内。"""
    v = pp.peak_week_km
    sim = f"peak_wk={v:.1f}"
    src = PUB_STELLINGWERFF_SRC
    tol = f"{PUB_WK_AVG_KM} <= peak_week_km <= {PUB_WK_PEAK_KM}（一手的均值..峰值）"
    det = (f"model peak_week_km={v:.1f} ; 一手 avg={PUB_WK_AVG_KM} peak={PUB_WK_PEAK_KM} "
           f"(km/wk, 3 名精英马拉松跑者)")
    ok = PUB_WK_AVG_KM <= v <= PUB_WK_PEAK_KM
    return (_ok("P10", "峰值周量落在 [一手均值, 一手峰值] 内", src, "CONFORM", sim,
                f"{PUB_WK_AVG_KM}/{PUB_WK_PEAK_KM} km", tol, det) if ok else
            _bad("P10", "峰值周量落在 [一手均值, 一手峰值] 内", src, "CONFORM", sim,
                 f"{PUB_WK_AVG_KM}/{PUB_WK_PEAK_KM} km", tol, det))


def p11_weekly_session_count(pp: P.PerParams) -> FactResult:
    """P11 CONFORM：周课次与一手（~13 次/周）在 +-1 内一致。"""
    s = pp.sess_per_week
    sim = f"sess={s}"
    src = PUB_STELLINGWERFF_SRC + " ; 另有 Casado 2022 的 11-14 课/周"
    tol = "|sess_per_week - 13| <= 1，且 8 <= sess_per_week <= 14"
    det = f"model sess_per_week={s} ; 一手 = {PUB_SESS_WK} (±1)"
    ok = abs(s - PUB_SESS_WK) <= 1 and 8 <= s <= 14
    return (_ok("P11", "周课次 vs 一手 ~13", src, "CONFORM", sim, "~13 sess/wk",
                tol, det) if ok else
            _bad("P11", "周课次 vs 一手 ~13", src, "CONFORM", sim, "~13 sess/wk",
                 tol, det))


def p12_sessions_vs_rest_day_arithmetic(pp: P.PerParams) -> FactResult:
    """P12 LIMIT：13-14 课/周与「有 1 个完全休息日」在**日程算术上装不下**。

    ⭐ 一手把两件事放进了同一句话：'~13 training sessions per week' 与
      '11 人中仅 3 人在赛前 5 天休息'（Solli 2014, SECOND）—— 而本模型的容量假设是
      「一天最多两练」⇒ 6 个活动日 x 2 = 12 课 ⇒ **13 课就装不下**。
      ⇒ 一手值与本模型的容量假设**互相矛盾**，本包把它判成 LIMIT（⛔ 不偷偷改容量）。
    """
    r = pp.rest_days_per_week
    a13 = P.session_arithmetic(13, r)
    an = P.session_arithmetic(pp.sess_per_week, r)
    m13 = P.min_rest_days_for(13)
    sim = f"cap={a13['capacity']} f13={a13['feasible']} fN={an['feasible']}"
    src = PUB_STELLINGWERFF_SRC + " ; 容量假设「一天最多两练」= ASSUME（本包显式写下的）"
    tol = "13 课/周在 rt 个休息日下**不可行**；本模型自己的课次**可行**；min_rest_days_for(13)==0"
    det = (f"rest_days/wk={r} => active={a13['active_days']} capacity={a13['capacity']} ; "
           f"13 课 feasible={a13['feasible']} ; {pp.sess_per_week} 课 feasible={an['feasible']} ; "
           f"min_rest_days_for(13)={m13}")
    ok = a13["feasible"] == 0 and an["feasible"] == 1 and m13 == 0
    retires = ("当一手给出「一天最多两练」之外的日程结构（例如三练日/交替双练）时，"
               "本条的容量假设应被替换，判级随之上调")
    return (_ok("P12", "13-14 课/周与完全休息日的日程算术冲突", src, "LIMIT", sim,
                "一手 ~13 课/wk vs 本模型 2 课/日容量", tol, det, retires) if ok else
            _bad("P12", "13-14 课/周与完全休息日的日程算术冲突", src, "LIMIT", sim,
                 "一手 ~13 课/wk vs 本模型 2 课/日容量", tol, det, retires))


# ======================================================================
# P13..P18 —— 停训信念 / 比例的不可识别 / 口径警告 / 峰值-均值比 / 守恒角点 / 10% 规则
# ======================================================================
def p13_detraining_belief_vs_model(pp: P.PerParams) -> FactResult:
    """P13 LIMIT：教练**假设**的「前 N 天不掉」被模型否掉；且 14 d 上一手与模型至少差 3 倍。

    ⚠ 判 LIMIT 的理由：一手（Barbieri 2023 全文逐字）给的是 **VO2max 保留率**（14 d 掉 4.7%），
      而本条算的是 **CTL 保留率** —— 两个不同的量（见 PUB_DETRAIN_CALIBER）⇒ 只能作
      **跨口径**落差报，⛔ 不是「模型偏悲观 6 倍」这种误差结论。
    ⚠ 第四条判据是**单向**的（「至少差 3 倍」）：比值更大 = 落差更大 = 同一句定性主张仍成立；
      反方向没有被主张 ⇒ 单向是这条主张**本身的形状**，⛔ 不是遗漏（对照「区间判决必须逐端点比」）。
    """
    t = pp.detrain_tol_days
    model = P.detraining_loss(t, pp.base.tau1, plateau_days=0)
    assumed = P.detraining_loss(t, pp.base.tau1, plateau_days=pp.plateau_days)
    gap = assumed - model
    m14 = P.detraining_loss(14, pp.base.tau1, plateau_days=0)
    ratio = (1.0 - m14) / PUB_DETRAIN_14D_LOSS
    sim = (f"loss{pp.detrain_tol_days}={model:.4f} gap={gap:.4f} tol={t} "
           f"loss14={1 - m14:.4f} ratio={ratio:.2f}")
    src = PUB_DETRAIN_SRC + (" ; 同一核的另一个点：transition_retention(f_load=0) == "
                            "detraining_loss(plateau=0)（⛔ 不是第二个模型）")
    tol = ("0.50 < loss <= 0.95 ; 14 <= T_detrain_tol <= 77（Hellard 自己的窗口边界）; "
           "|假设 - 模型| >= 0.05 ; "
           "(1 - loss14) / 0.047 >= 3.0（跨口径落差下界, ⚠ 单向）")
    det = (f"T_detrain_tol={t} d ; 模型保留={model:.4f}（掉 {(1 - model) * 100:.1f}%）; "
           f"教练假设（前 {pp.plateau_days} d 不掉）={assumed:.4f} ; 差={gap:.4f} ; tau1={pp.base.tau1} ; "
           f"14 d：模型 CTL 掉 {(1 - m14) * 100:.1f}% vs 一手 VO2max 掉 "
           f"{PUB_DETRAIN_14D_LOSS * 100:.1f}% => 比值 {ratio:.2f}（{PUB_DETRAIN_CALIBER}）")
    ok = ((0.50 < model <= 0.95) and (14 <= t <= 77) and (gap >= 0.05)
          and (ratio >= 3.0))
    retires = ("当一手给出 elite 停训后的**定量 CTL 等价量**（而不是 VO2max 保留率）时，"
               "本条应从 LIMIT 升为 CONFORM，并把跨口径落差换成那个同口径的差")
    pub = ("一手 14 d 停训 VO2max 掉 4.7%（Houmard 1992，经 Barbieri 2023 全文逐字转引）；"
           "模型同 14 d 的 CTL 代价见末行 ⇒ 两个口径至少差 3 倍（⚠ 跨口径, ⛔ 非模型误差；"
           "⚠ 与 Issurin 30+/-5 d 残效窗冲突）")
    sim_bad = (f"loss{pp.detrain_tol_days}={model:.4f} gap={gap:.4f} tol={t} "
               f"loss14={1 - m14:.4f} ratio={ratio:.2f}")
    return (_ok("P13", "停训信念 vs 模型（2 周代价 + 无阈值 + 跨口径落差）", src, "LIMIT", sim,
                pub, tol, det, retires)
            if ok else
            _bad("P13", "停训信念 vs 模型（2 周代价 + 无阈值 + 跨口径落差）", src, "LIMIT", sim_bad,
                 pub, tol, det, retires))


def p14_ratio_not_identifiable_position_is(pp: P.PerParams) -> FactResult:
    """P14 LIMIT：b:r **比例**不是可识别的控制量，**位置**才是（最短的那个实验）。

    ⭐ 两条证据：
      ① b 从 1 扫到 6，form **不是** b 的单调函数（b=4 反而比 b=1 更差）
         —— 因为减载周的**个数**也随 b 跳变（8->4->4->3 个）⇒ 两个效应混在一起；
      ② 同一个 b:r 比、同样的减载周数，只把**相位**平移 1 周，form 就变了 0.33 AU。
      ⇒ 控制量必须写成「位置」(`t_deload_pos`)，⛔ 不能只写「3:1」。
    """
    curve = P.b_ratio_sweep(DAYS, TOTAL, pp)
    forms = {b: v["form"] for b, v in curve.items()}
    ndl = {int(v["n_deload_weeks"]) for v in curve.values()}
    pos = P.position_effect(DAYS, TOTAL, pp, shifts=(0, 1, 2, 3))
    span = max(pos.values()) - min(pos.values())
    sim = f"span={span:.4f} ndl={len(ndl)}"
    src = ("教科书处方 3:1（SECOND，见 README 出处表）; 模型侧: _deload_weeks 的 shift 参数"
           "只平移相位、不改个数 —— 这正是把比例与位置分成两个控制量的那一步")
    tol = ("相位效应 span >= 0.10 AU ; 相位必须落在自己循环内 "
           "(0 <= shift < b+r) ; b-sweep 非单调且减载周数取 >= 2 个不同值")
    det = (f"b-sweep form={ {b: round(f, 4) for b, f in forms.items()} } ; "
           f"n_deload_weeks 的取值集合={sorted(ndl)} ; "
           f"position_effect span={span:.4f} ({ {k: round(v, 4) for k, v in pos.items()} })")
    nonmono = min(forms.values()) < forms[min(forms)] - 0.05
    phase_ok = 0 <= pp.deload_shift_weeks < pp.b_weeks + pp.r_weeks
    ok = span >= 0.10 and phase_ok and nonmono and len(ndl) >= 2
    retires = ("当出现一份把「减载**位置**」当作自变量的对照研究时，本条可从 LIMIT "
               "升为 CONFORM（当前位置的重要性只有模型侧证据）")
    return (_ok("P14", "b:r 比例不可识别、减载**位置**可识别", src, "LIMIT", sim,
                "3:1 处方（SECOND）+ 模型侧相位实验", tol, det, retires) if ok else
            _bad("P14", "b:r 比例不可识别、减载**位置**可识别", src, "LIMIT", sim,
                 "3:1 处方 + 模型侧相位实验", tol, det, retires))


def p15_session_share_caliber_warning(pp: P.PerParams) -> FactResult:
    """P15 LIMIT：**课次占比**不是**负荷占比**（一手 74% 是课次口径）。

    ⭐ 一手逐字：'Of the 606 total training sessions, ~74%, 11%, and 15% were completed at
      an intensity in Zone 1, Zone 2 and Zone 3' —— 这是**课次**份额。
      把一个课次份额当成负荷份额，正是本域最常见的口径滑移（准则 16：代理量当锚点会双向错）。
      ⇒ 本条的断言形状就是**不许相等**：|lit_share - 0.74| >= 0.05。
    """
    v = pp.lit_share
    sim = f"lit_share={v:.3f} gap={abs(v - PUB_ZONE1_SHARE):.3f}"
    src = PUB_STELLINGWERFF_SRC + " ; ⚠ 口径: 74% 是**课次**份额，⛔ 不是负荷份额"
    tol = "|lit_share - 0.74| >= 0.05（口径警告）且 lit_share >= 0.80（Casado 2022 的 >=80% 低强度）"
    det = (f"model lit_share={v:.3f}（低强度负荷份额）; 一手课次份额={PUB_ZONE1_SHARE} ; "
           f"gap={abs(v - PUB_ZONE1_SHARE):.3f}")
    ok = abs(v - PUB_ZONE1_SHARE) >= 0.05 and v >= 0.80
    retires = ("当一手给出**以时间/负荷加权**的低强度份额（而不是课次份额）时，本条应换成"
               "那个口径的正面对拍（当前只做口径警告）")
    return (_ok("P15", "课次份额 != 负荷份额（口径警告）", src, "LIMIT", sim,
                "74% 课次份额（一手）", tol, det, retires) if ok else
            _bad("P15", "课次份额 != 负荷份额（口径警告）", src, "LIMIT", sim,
                 "74% 课次份额", tol, det, retires))


def p16_peak_mean_ratio_vs_trimp(pp: P.PerParams) -> FactResult:
    """P16 CONFORM：峰值/均值负荷比 vs 一手的 TRIMP 比（4437/3082）。

    ⭐ 一手给的是**负荷量**（TRIMP AU）的峰值与均值 ⇒ 这个比值是**同口径**的
      （⛔ 不是把 km 与 AU 混在一起）—— 这是本包里罕见的一次「模型常数 vs 一手数」
      的同口径对拍，也是 w_max_rel=1.45 这个自选常数的**唯一**校准点（误差 0.7%）。
    """
    pub = PUB_TRIMP_PEAK / PUB_TRIMP_MEAN
    rel = abs(pp.w_max_rel - pub) / pub
    sim = f"w_max_rel={pp.w_max_rel:.3f} rel={rel:.4f}"
    src = PUB_STELLINGWERFF_SRC + f" ; TRIMP peak/mean = {PUB_TRIMP_PEAK}/{PUB_TRIMP_MEAN}"
    tol = "5%（一手是案例研究，n=3；⛔ 不是总体分布）"
    det = (f"model w_max_rel={pp.w_max_rel:.4f} ; 一手 peak/mean={pub:.4f} ; "
           f"相对差={rel * 100:.2f}%（low={PUB_TRIMP_LOW} 未用于本比）")
    ok = rel <= 0.05
    retires = ("当出现 n>10 的 TRIMP（或等价负荷量）peak/mean 分布时，本条应换成该分布的对拍，"
               "并给区间而不是点值")
    return (_ok("P16", "峰值/均值负荷比 vs 一手 TRIMP 比", src, "CONFORM", sim,
                f"{pub:.4f}", tol, det, retires) if ok else
            _bad("P16", "峰值/均值负荷比 vs 一手 TRIMP 比", src, "CONFORM", sim,
                 f"{pub:.4f}", tol, det, retires))


def p17_conservation_corner_vs_prescription(pp: P.PerParams) -> FactResult:
    """P17 PRED：**总量守恒 + 每日有上界**的口径下，最优停止是角点，且比处方长一个量级。

    ⚠ 这是一条**否定性**的 PRED：它说的不是「模型预测减量 52 天」，而是
      「**守恒口径本身**在这个模型里不可用」—— 因为 phi 在赛前 ~3 周内为负（P8），
      所以把总量守恒就必然要求末尾空掉一大段。⇒ 一手的 2 周处方与守恒口径**不能同时**为真。
    """
    c = P.conservation_taper(DAYS, TOTAL, pp)
    r = c["ratio_vs_prescription"]
    sim = f"ratio={r:.3f} taper_len={c['taper_len_days']:.0f}"
    src = ("模型侧推论（核 + 守恒约束）; 对拍对象 = 一手 2 周处方（" + PUB_BOSQUET + "）; "
           "A4 L10（最优停时）里禁止「固定日历停止最优」的那一节")
    tol = "ratio_vs_prescription > 2.0（⇒ 守恒口径与处方相差一个量级）"
    det = (f"w_max_rel={pp.w_max_rel} => 装载日={c['loaded_days']:.0f}/{DAYS} "
           f"载荷占比={c['frac_loaded']:.3f} ; 减量长={c['taper_len_days']:.0f} d ; "
           f"= 处方({pp.taper_days} d) 的 {r:.2f} 倍")
    ok = r > 2.0
    retires = ("当总量守恒口径被换成「块负荷给定 + 末端附加」时，本条不适用 —— "
               "那个口径的结论在 P6（T* = 22 d）")
    return (_ok("P17", "守恒口径下的停止角点 vs 处方（否定性 PRED）", src, "PRED", sim,
                f"处方 {pp.taper_days} d", tol, det, retires) if ok else
            _bad("P17", "守恒口径下的停止角点 vs 处方（否定性 PRED）", src, "PRED", sim,
                 f"处方 {pp.taper_days} d", tol, det, retires))


def p18_deload_vs_step_cap(pp: P.PerParams) -> FactResult:
    """P18 LIMIT：3:1 的减载周与「周负荷增幅 <= 10%」**不能同时**为真。

    ⭐ 两条规则都写在教科书里，而它们在同一张计划表上互相打架：
      * 普通递进周之间：+2.9%（满足 10% 规则）
      * 跨过减载周那一步：**+71.1%**（远超 10%）
      ⇒ 判 LIMIT：谁说「本计划同时满足 3:1 与 10% 规则」，谁就得先说明那一步怎么算的。
    """
    nw = max(2, int(round(pp.macro_weeks)))
    s = P.weekly_steps(nw, pp)
    sim = f"ramp={s['max_ramp_step']:.4f} post={s['post_deload_step']:.4f}"
    src = ("3:1 = 教科书惯例（⛔ 无 RCT/期刊一手，见 README §6.2）；"
           "10% 规则 = Buist 2008 Am J Sports Med 36(1):33-39 "
           "doi:10.1177/0363546507307505 的 GRONORUN RCT（n=532）判它**无预防效果**"
           "（RRI 20.8% vs 20.3%, P=.90）⇒ 它是**未获验证的惯例**，⛔ 不是生理阈值；"
           "模型侧: _deload_weeks + _envelope_weekly（本包自己的周乘子）")
    tol = ("max_ramp_step <= load_step_cap（普通周）且 post_deload_step > load_step_cap"
           "（跨减载周）且 n_transitions >= 1")
    det = (f"n_weeks={nw} b:r={pp.b_weeks}:{pp.r_weeks} depth={pp.deload_depth:.2f} "
           f"ramp_start={pp.ramp_start:.2f} ; 普通步={s['max_ramp_step'] * 100:.1f}% ; "
           f"跨减载步={s['post_deload_step'] * 100:.1f}% ; cap={pp.load_step_cap * 100:.0f}% ; "
           f"减载周={s['n_deload_weeks']:.0f} 转换点={s['n_transitions']:.0f}")
    ok = (s["max_ramp_step"] <= pp.load_step_cap
          and s["post_deload_step"] > pp.load_step_cap
          and s["n_transitions"] >= 1)
    retires = ("当一份一手把「10% 规则」明确限定为「**不含**减载后的回升步」时，"
               "本条应降级为口径注记（当前 3:1 侧仍是 SECOND，无法定谁优先；"
               "10% 侧的一手 Buist 2008 只否定了「作为预防阈值」的效力，"
               "⛔ 没有给出替代阈值）")
    return (_ok("P18", "3:1 减载 vs 10% 步进上限（两条规则互斥）", src, "LIMIT", sim,
                "10% 规则: Buist 2008 RCT 判无预防效果（基准=惯例，⛔ 非阈值）",
                tol, det, retires) if ok else
            _bad("P18", "3:1 减载 vs 10% 步进上限（两条规则互斥）", src, "LIMIT", sim,
                 "10% 规则: Buist 2008 RCT 判无预防效果（基准=惯例，⛔ 非阈值）",
                 tol, det, retires))


# ======================================================================
# P19..P22 —— 年日历 / 模型排序 / 过渡期 / 两通道常数关系
# ======================================================================
def p19_annual_calendar_tiling(pp: P.PerParams) -> FactResult:
    """P19 CONFORM：年计划的**日历自洽**（整数个中观周期铺满 + 峰数装得进比赛数）。"""
    horizon = pp.macro_weeks * 7
    t = P.calendar_tiling(pp, horizon)
    sim = f"n_meso={t['n_meso']:.0f} rem={t['remainder_days']:.0f} T={horizon}"
    src = ("结构性（本包自己的日历约束）; T_meso 的常见值 3 周 = PRED；"
           "比赛场次 6 +/- 2 场/年 = Casado 2022（SECOND）")
    tol = ("remainder_days == 0（整数个中观周期铺满宏观周期）; 4 <= n_meso <= 52; "
           "1 <= n_peak <= n_comp_yr; transition_days <= meso_days")
    det = (f"macro={pp.macro_weeks} wk = {horizon} d ; meso={pp.meso_days} d => "
           f"n_meso={t['n_meso']:.0f} 余 {t['remainder_days']:.0f} d ; "
           f"n_peak={pp.n_peak} n_comp_yr={pp.n_comp_yr} ; "
           f"transition={pp.transition_days} d vs meso={pp.meso_days} d")
    ok = (t["remainder_days"] == 0 and 4 <= t["n_meso"] <= 52
          and 1 <= pp.n_peak <= pp.n_comp_yr and pp.transition_days <= pp.meso_days)
    return (_ok("P19", "年/准备期日历自洽（中观周期整铺 + 峰数可行）", src, "CONFORM", sim,
                "T_meso 3 周（PRED）+ 6 场/年（SECOND）", tol, det) if ok else
            _bad("P19", "年/准备期日历自洽（中观周期整铺 + 峰数可行）", src, "CONFORM", sim,
                 "T_meso 3 周（PRED）", tol, det))


def p20_model_ordering_and_family_gaps(pp: P.PerParams) -> FactResult:
    """P20 PRED：六个周期模型的**排序**、**同族对**与**两个缺口的带**（同总负荷下）。

    ⭐ 这是本域"可证伪预测"的主条：在同一条总负荷约束下，
      REVERSE > DOUBLE > BLOCK_ATR > {UNDULATING ~ LINEAR_CLASSIC} > CONJUGATE，
      其中 UNDULATING 与 LINEAR_CLASSIC 的差**必须小**（同族），REVERSE 与 DOUBLE 的差
      **必须大**（不同族）。四条断言各自有独立的坏输入（见 BAD_INPUTS['P20']）。
    """
    m = P.model_comparison(DAYS, TOTAL, pp)
    order = sorted(m, key=lambda k: -m[k])
    gap_ul = m["UNDULATING"] - m["LINEAR_CLASSIC"]
    gap_rd = m["REVERSE"] - m["DOUBLE"]
    sim = (f"UL={gap_ul:.4f} RD={gap_rd:.4f} first={order[0][:4]} second={order[1][:4]} "
           f"last={order[-1][:4]}")
    src = ("模型侧（本包自己的六模型 + kappa 集中通道）; 排序的**唯一**一手锚点 = "
           + PUB_MOLMEN_SRC + " 的 BP > TRAD 方向；其余名次的幅度均无一手值 ⇒ PRED")
    tol = ("① REVERSE 第一 / DOUBLE 第二 / CONJUGATE 最后 ; "
           "② 0.005 < UNDULATING - LINEAR_CLASSIC < 0.05 ; "
           "③ 0.15 < REVERSE - DOUBLE < 0.35 ; ④ BLOCK_ATR > LINEAR_CLASSIC")
    det = (f"form: { {k: round(v, 4) for k, v in sorted(m.items(), key=lambda kv: -kv[1])} } ; "
           f"UL 缺口={gap_ul:+.4f} RD 缺口={gap_rd:+.4f} ; 排序={'>'.join(order)}")
    c1 = order[0] == "REVERSE" and order[1] == "DOUBLE" and order[-1] == "CONJUGATE"
    c2 = 0.005 < gap_ul < 0.05
    c3 = 0.15 < gap_rd < 0.35
    c4 = m["BLOCK_ATR"] > m["LINEAR_CLASSIC"]
    ok = c1 and c2 and c3 and c4
    retires = ("当一手给出**同总负荷**下三个以上周期模型的比赛成绩对照时，本条的排序部分"
               "应从 PRED 升为 CONFORM，并按那个对照的效应量重设缺口带")
    return (_ok("P20", "六模型排序 + 同族/异族缺口带", src, "PRED", sim,
                "只有 BP>TRAD 方向有一手（SMD 0.40）", tol, det, retires) if ok else
            _bad("P20", "六模型排序 + 同族/异族缺口带", src, "PRED", sim,
                 "只有 BP>TRAD 方向有一手", tol, det, retires))


def p21_transition_active_phase_advantage(pp: P.PerParams) -> FactResult:
    """P21 PRED：过渡期的**主动段**比整段完全休息多留 3 个百分点以上的 CTL。

    ⭐ 结构（两阶段过渡）是 LIT，幅度是 PRED；用的是与停训**同一个核**（P13）。
      ⛔ 这条**不是**在证明"过渡期该练"：它证明的是"同一段天数里，完全休息是有代价的"，
      而代价的大小由 tau1 定 —— 所以这条与 P13 共享一个承重常数。
    """
    eff = P.transition_effective_load(pp)
    ret = P.transition_retention(pp.transition_days, eff, pp.base.tau1)
    rest = P.transition_retention(pp.transition_days, 0.0, pp.base.tau1)
    adv = ret - rest
    sim = f"adv={adv:.4f} ret={ret:.4f} T={pp.transition_days}"
    src = ("结构: 过渡期两阶段（LIT，Sports 2025/2026）; 有效负荷折算 f/2 = PRED; "
           "核: 与 P13 同一个（A3 的 tau1）")
    tol = "adv >= 0.03 ; ret >= 0.70"
    det = (f"trans_mode={pp.trans_mode} ({P.TRANS_MODES[pp.trans_mode]}) "
           f"f_transition_load={pp.f_transition_load:.2f} => 有效负荷={eff:.3f} ; "
           f"T={pp.transition_days} d ; 主动段保留={ret:.4f} 完全休息={rest:.4f} 差={adv:+.4f} ; "
           f"tau1={pp.base.tau1}")
    ok = adv >= 0.03 and ret >= 0.70 and pp.trans_mode in (0, 1, 2)
    retires = ("当一手给出过渡期（休赛期）负荷方案与随后赛季早期成绩的对照时，"
               "本条的幅度应从 PRED 升为 CONFORM")
    return (_ok("P21", "过渡期主动段的保留优势", src, "PRED", sim,
                "无一手幅度值（结构与核有出处）", tol, det, retires) if ok else
            _bad("P21", "过渡期主动段的保留优势", src, "PRED", sim,
                 "无一手幅度值", tol, det, retires))


def p22_channel_constant_relations(pp: P.PerParams) -> FactResult:
    """P22 PRED：两条通道的常数关系（强度通道的残效更短、急性疲劳更大）。

    ⭐ 这些关系是**结构**断言（不是数值对拍）：一旦谁把强度通道的时间常数设得比量通道
      还长，P3/P20 的结论就会变号 —— 而那是另一个模型，不是本包的一个参数微调。
      ⇒ 本条的作用是**把参数域**钉住，让 P20 的排序有明确的前置条件。
    """
    b = pp.base
    sim = (f"ti={pp.tau1_int}/{pp.tau2_int} tv={b.tau1}/{b.tau2} "
           f"hg={pp.h_int}/{pp.g_int}")
    src = ("模型侧结构断言（本包的 PRED）：强度通道的适应残效更短、单位负荷的急性疲劳更大; "
           "⚠ 这两个方向**未取到一手数值**，见 README 的未核行")
    tol = ("0 < tau2_int < tau1_int <= tau1_vol ; 0 < tau2_vol < tau1_vol ; "
           "tau2_int <= tau2_vol ; h_int > g_int > 0 ; 0 < lo < hi < 1 ; int_frac > 0")
    det = (f"量通道 tau1/tau2={b.tau1}/{b.tau2} ; 强度通道 tau1/tau2={pp.tau1_int}/{pp.tau2_int} ; "
           f"g_int={pp.g_int} h_int={pp.h_int} ; 份额=[{pp.is_share_lo},{pp.is_share_hi}] ; "
           f"int_frac={pp.int_frac}")
    ok = (0 < pp.tau2_int < pp.tau1_int <= b.tau1
          and 0 < b.tau2 < b.tau1
          and pp.tau2_int <= b.tau2
          and pp.h_int > pp.g_int > 0
          and 0 < pp.is_share_lo < pp.is_share_hi < 1
          and pp.int_frac > 0)
    retires = ("当一手给出强度与量各自的适应时间常数（或急性:慢性比）时，"
               "本条应换成数值对拍并升为 CONFORM")
    return (_ok("P22", "两通道常数的结构关系", src, "PRED", sim,
                "结构断言（无数值一手）", tol, det, retires) if ok else
            _bad("P22", "两通道常数的结构关系", src, "PRED", sim,
                 "结构断言（无数值一手）", tol, det, retires))


# ======================================================================
FACTS = [
    p1_block_vs_linear_shape_direction,
    p2_concentration_channel_magnitude_band,
    p3_reverse_two_calibers_sign_flip,
    p4_two_channel_identity_a3,
    p5_projection_law,
    p6_taper_duration_vs_bosquet,
    p7_taper_prescription_triple,
    p8_phi_interior_max_in_medium_window,
    p9_residual_window_shares,
    p10_peak_week_volume_band,
    p11_weekly_session_count,
    p12_sessions_vs_rest_day_arithmetic,
    p13_detraining_belief_vs_model,
    p14_ratio_not_identifiable_position_is,
    p15_session_share_caliber_warning,
    p16_peak_mean_ratio_vs_trimp,
    p17_conservation_corner_vs_prescription,
    p18_deload_vs_step_cap,
    p19_annual_calendar_tiling,
    p20_model_ordering_and_family_gaps,
    p21_transition_active_phase_advantage,
    p22_channel_constant_relations,
]

FACT_ID = {fn(P.PerParams()).id: fn for fn in FACTS}


# ======================================================================
# 喂靶：每条 fact 的**具名坏输入**（准则 10）
#   ⚠ 只许扰动**模型输入**，⛔ 不许扰动**期望值**（PUB_* 是期望，改了就是假红）。
#   每一条都在 2026-10-16 用 `run_periodization.py --selftest` 实测过会变红。
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict]] = {
    "P1": [{"dip_depth": 0.0}, {"dip_days": 0}, {"blk_days": 60}, {"blk_days": 7},
           {"real_days": 0}],
    "P2": [{"g_conc": 0.9}, {"g_conc": 0.0}, {"g_conc_fault": 0.10}, {"real_days": 0}],
    "P3": [{"reverse_fault": True}, {"is_share_lo": 0.40}, {"is_share_hi": 0.05}],
    "P4": [{"channel_fault": True}],
    "P5": [{"phi_probe": 0}],
    "P6": [{"base": {"tau2": 25.0}}, {"base": {"tau2": 30.0}}],
    "P7": [{"taper_f_vol": 0.9}, {"taper_f_int": 0.45}, {"taper_f_freq": 0.5}],
    "P8": [{"base": {"tau2": 25.0}}, {"base": {"tau2": 30.0}}, {"base": {"tau1": 21.0}}],
    "P9": [{"base": {"tau2": 30.0}}, {"base": {"tau2": 25.0}}, {"base": {"tau1": 60.0}}],
    "P10": [{"peak_week_km": 300.0}, {"peak_week_km": 150.0}],
    "P11": [{"sess_per_week": 7}, {"sess_per_week": 20}],
    "P12": [{"rest_days_per_week": 0}, {"rest_days_per_week": 6}],
    "P13": [{"base": {"tau1": 5.0}}, {"plateau_days": 0}, {"detrain_tol_days": 7},
            {"detrain_tol_days": 200}, {"base": {"tau1": 200.0}}],
    "P14": [{"deload_depth": 0.0}, {"b_weeks": 15}, {"deload_shift_weeks": 99}],
    "P15": [{"lit_share": 0.74}, {"lit_share": 0.70}],
    "P16": [{"w_max_rel": 3.0}, {"w_max_rel": 1.0}],
    "P17": [{"taper_days": 30}, {"w_max_rel": 1.0}],
    "P18": [{"ramp_start": 0.05}, {"deload_depth": 0.0}, {"load_step_cap": 0.9},
            {"r_weeks": 0}, {"b_weeks": 24}],
    "P19": [{"meso_days": 20}, {"macro_weeks": 25}, {"meso_days": 100}, {"n_peak": 9},
            {"n_comp_yr": 0}, {"transition_days": 35}],
    "P20": [{"undul_amp": 0.6}, {"undulate_span": 14}, {"focus_und": 0.4}, {"focus_lin": 0.95},
            {"focus_conj": 0.9}, {"focus_rev": 0.5}, {"focus_dbl": 0.5}, {"int_frac": 3.0},
            {"tau2_int": 30.0}, {"dbl_gap_weeks": 4}, {"h_int": 0.5}, {"g_int": 2.0},
            {"is_share_hi": 0.05}, {"is_share_lo": 0.40}],
    "P21": [{"trans_mode": 0}, {"f_transition_load": 0.0}, {"transition_days": 2},
            {"transition_days": 35}, {"trans_mode": 3}],
    "P22": [{"tau1_int": 60.0}, {"tau2_int": 30.0}, {"h_int": 0.5}, {"g_int": 2.0},
            {"is_share_hi": 0.05}, {"is_share_lo": 0.40}, {"int_frac": 0.0}],
}

SELFTEST_MUST_FAIL = set(BAD_INPUTS)


def apply_override(base: P.PerParams, override: Dict) -> P.PerParams:
    """⛔ 只改**模型输入**：`M.Params` 的字段（经 "base" 子字典）与 `PerParams` 的字段。

    未知键**抛异常**（⛔ 不静默忽略 —— 一个被忽略的喂靶键会让该 fact 假绿）。
    """
    bd = {f: getattr(base.base, f) for f in base.base.__dataclass_fields__}
    rd = {f: getattr(base, f) for f in base.__dataclass_fields__ if f != "base"}
    for k, v in override.items():
        if k == "base":
            if not isinstance(v, dict):
                raise KeyError("apply_override: 'base' 的值必须是 dict（M.Params 的字段）")
            for kk, vv in v.items():
                if kk not in bd:
                    raise KeyError(f"apply_override: base.{kk!r} 不是 M.Params 的字段")
                bd[kk] = vv
        elif k in bd:
            bd[k] = v
        elif k in rd:
            rd[k] = v
        else:
            raise KeyError(f"apply_override: {k!r} 既不是 M.Params 也不是 PerParams 的字段"
                           f" —— ⛔ 喂靶键不许被静默忽略")
    return P.PerParams(base=M.Params(**bd), **rd)


# ======================================================================
# ③ NOOP_INPUTS —— 每条事实的**无关扰动**（应当**保持绿**）
#   ⚠ 每一条都必须**真的动过某个量**（见 control_audit 的 perturbation_real）。
# ======================================================================
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "P1": [{"sess_per_week": 9}],          # 日程 vs 形状效应
    "P2": [{"sess_per_week": 9}],          # 日程 vs 集中通道幅度
    "P3": [{"peak_week_km": 205.0}],       # 峰值周量 vs 反序两口径
    "P4": [{"undul_amp": 0.6}],            # 波动幅度 vs A3 恒等式
    "P5": [{"sess_per_week": 9}],          # 日程 vs 投影律
    "P6": [{"sess_per_week": 9}],          # 日程 vs 减量时长
    "P7": [{"sess_per_week": 9}],          # 日程 vs 减量三元组
    "P8": [{"sess_per_week": 9}],          # 日程 vs 核的窗口结构
    "P9": [{"sess_per_week": 9}],          # 日程 vs 窗口份额
    "P10": [{"meso_days": 24}],            # 中观周期长度 vs 峰值周量
    "P11": [{"undul_amp": 0.6}],           # 波动幅度 vs 周课次
    "P12": [{"meso_days": 24}],            # 中观周期长度 vs 日程算术
    "P13": [{"sess_per_week": 9}],         # 日程 vs 停训代价
    "P14": [{"sess_per_week": 9}],         # 日程 vs 减载位置
    "P15": [{"meso_days": 24}],            # 中观周期长度 vs 课次份额口径
    "P16": [{"sess_per_week": 9}],         # 日程 vs 峰值/均值比
    "P17": [{"sess_per_week": 9}],         # 日程 vs 守恒角点
    "P18": [{"sess_per_week": 9}],         # 日程 vs 10% 规则（⛔ 周乘子与课次无关）
    "P19": [{"sess_per_week": 9}],         # 日程 vs 日历铺砌
    "P20": [{"sess_per_week": 9}],         # 日程 vs 模型排序
    "P21": [{"sess_per_week": 9}],         # 日程 vs 过渡期保留
    "P22": [{"sess_per_week": 9}],         # 日程 vs 通道常数关系
}

RED_STATUSES = ("FAIL", "ERROR", "SKIP")      # 与 run_periodization.RED 同一把尺子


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
        return self.reddened and self.noop_ok and self.perturbation_real


def _run_all(pp: P.PerParams) -> Dict[str, FactResult]:
    out: Dict[str, FactResult] = {}
    for fn in FACTS:
        try:
            r = fn(pp)
        except Exception as exc:                          # noqa: BLE001
            out[fn.__name__] = FactResult("??", fn.__name__, "-", "-", "ERROR",
                                          f"raised: {exc!r}", "-", "-", "-")
            continue
        out[r.id] = r
    return out


def _safe_run(fid: str, pp: P.PerParams) -> FactResult:
    fn = FACT_ID[fid]
    try:
        return fn(pp)
    except Exception as exc:                              # noqa: BLE001
        return FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                          f"raised: {exc!r}")


def control_audit(pp: Optional[P.PerParams] = None) -> List[FactControl]:
    """⭐ 逐条事实跑**双向**负控（与 ext/recovery/facts_recovery.py 同形）。"""
    pp = pp or P.PerParams()
    base = _run_all(pp)
    recs: List[FactControl] = []
    for fn in FACTS:
        fid = fn(pp).id
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        st_bad = [_safe_run(fid, apply_override(P.PerParams(), ov)).status for ov in bads]
        n_red = sum(1 for s in st_bad if s in RED_STATUSES)
        n_fail = sum(1 for s in st_bad if s == "FAIL")
        n_green = 0
        witnesses: List[str] = []
        for ov in noops:
            r_np = _safe_run(fid, apply_override(P.PerParams(), ov))
            if r_np.status == "PASS":
                n_green += 1
            cur = _run_all(apply_override(P.PerParams(), ov))
            changed = [k for k in base if k in cur and cur[k].sim != base[k].sim]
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
