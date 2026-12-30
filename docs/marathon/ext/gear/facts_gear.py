"""
facts_gear.py -- the falsifiable facts of the running-shoe layer.

Every fact returns a FactResult with a tolerance and a named first-hand source
(or an explicit UNVERIFIED label).  Every fact has a NAMED BAD INPUT in
BAD_INPUTS that must turn it red (engineering principle 10: a guard has to be
shown to fail on a known-bad sample), AND a NO-OP input that must leave it green
(else the "red" proves nothing -- an always-red fact has no discriminating power).

Tiers (same vocabulary as A3's sim/README.md)
    REPRO   the model reproduces a published number it was NOT fitted to
    CALIB   the number IS a model input -- no independent falsification power,
            declared explicitly in `detail`
    CONFORM the model's structure conforms to a published (often qualitative)
            claim; the check is an inequality with a stated tolerance
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Callable, Dict, List, Optional, Tuple

import model_gear as G

PP = 100.0   # percent-point factor


@dataclass
class FactResult:
    id: str
    name: str
    source: str
    tier: str
    status: str          # PASS | FAIL | SKIP | ERROR
    sim: str
    published: str
    tol: str
    detail: str


def _abs(cond: bool, fid, name, source, tier, sim, pub, tol, detail) -> FactResult:
    return FactResult(fid, name, source, tier,
                      "PASS" if cond else "FAIL", sim, pub, tol, detail)


def _err(fid, name, source, tier, detail) -> FactResult:
    return FactResult(fid, name, source, tier, "ERROR", "-", "-", "-", detail)


def _skip(fid, name, source, tier, detail) -> FactResult:
    return FactResult(fid, name, source, tier, "SKIP", "-", "-", "-", detail)


# ======================================================================
# GG0 -- dimensions (the layer must be dimensionally self-consistent)
# ======================================================================
def gg0_dimensions(p: G.GearParams) -> FactResult:
    units = dict(G.SYMBOL_UNITS)
    units.update(p.unit_overrides)
    errs = G.check_dimensions(units)
    n, tot = len(errs), len(G.EQUATIONS)
    return _abs(not errs, "GG0", "量纲自洽（13 条方程）",
                "本模块 §6 EQUATIONS；单位表 = A2-ontology-units.md + 本模块新增符号",
                "CONFORM",
                sim=f"{tot - n}/{tot} 条量纲平衡",
                pub="0 条不合（这是本模块自己的字面约束，不是文献值）",
                tol="0",
                detail=("方程全部平衡。⚠ 已知盲区：解析器支持「· 链 + 一层 /」，"
                        "⛔ 不支持括号（`rad/(N·m)` 必须写成 `rad·N⁻¹·m⁻¹`）；"
                        "无法解析的符号会【报成 residual】而不是被跳过。\n"
                        + ("\n".join(errs) if errs else "  (无 residual)")))


# ======================================================================
# GG1 -- the composite super-shoe economy gain
# ======================================================================
def gg1_supershoe_re(p: G.GearParams) -> FactResult:
    s1 = G.DEMO_SHOES[G.CLASS_S1]
    sim = G.re_gain(s1, p)                       # mass-matched: Hoogkamer's design
    lo, hi = G.PUB_HOOG_NP_AB, G.PUB_HOOG_NP_NS
    d_lo, d_hi = abs(sim - lo), abs(sim - hi)
    tol = 0.0075
    ok = max(d_lo, d_hi) <= tol
    return _abs(ok, "GG1", "超级跑鞋的综合经济性改善 delta_re（质量配对）",
                "Hoogkamer 2018 Sports Med 48(4):1009-1019 doi:10.1007/s40279-017-0811-2 "
                "PMID 29143929（n=18，14/16/18 km/h，质量配对，两者 p<0.001）",
                "CALIB",
                sim=f"{sim*100:.3f}%",
                pub=f"NP vs NS {hi*100:.2f}% / NP vs AB {lo*100:.2f}%",
                tol=f"±{tol*100:.2f} pp",
                detail=(f"与两个对照分别差 {d_hi*100:.3f} / {d_lo*100:.3f} pp。"
                        f"⚠ **CALIB**: g_plate_max 就是由这一条定标的 ⇒ "
                        f"本事实【没有】独立的证伪力，它只声明「模型与该文献相容」。\n"
                        f"⭐ 归口说明：Hoogkamer 的 4.16% 是【中底材料+刚性板】的复合效应；"
                        f"本模型把它整体记入 plate 通道（g_er 保持 0，⛔ 不声称任何拆分）。\n"
                        f"⭐ 该文献逐字：'observed percent changes were INDEPENDENT of "
                        f"running velocity (14-18 km/h)' ⇒ 「超鞋效应在高配速更大」"
                        f"这个前提**不成立**（见 README §反驳）。"))


# ======================================================================
# GG2 -- the mass penalty, and its MEASURED intensity dependence
# ======================================================================
def gg2_mass_intensity(p: G.GearParams) -> FactResult:
    """Scale-free part of RC-2020: the RATIO of the +100 g penalty, 95% vs 85% VT2.

    ⚠ 2026-10-16 订正（本条被 GG10 的独立对拍推翻过一次）：
      原版断言 `sim 7.400% == published 7.40%`。它有两处病：
        ① 按构造恒真 —— 2 个点解 2 个未知数（alpha_mass, p_v），残差必然是 0；
        ② 把 RC-2020 的【点估计】当成了量级的真值。GG10 用一条独立试验证明
           那个量级高估约 7.4x，根因 = 拿点估计当锚点而没有传播它自己的 CI。
      ⇒ 本事实**撤回绝对量级**，只保留【比值】—— 它对共模偏置免疫；
        绝对量级交给 GG10（独立来源、样本外、预注册判据）。
    """
    tol = 0.01
    ratio_sim = (G.mass_term(100.0, G.PUB_RC_V95, p)
                 / G.mass_term(100.0, G.PUB_RC_V85, p))
    ratio_pub = G.PUB_RC_MASS_95 / G.PUB_RC_MASS_85
    d_ratio = abs(ratio_sim - ratio_pub)
    e85 = G.mass_term(100.0, G.PUB_RC_V85, p)
    ok = d_ratio <= tol
    return _abs(ok, "GG2", "强度依赖的【形状】（比值）被复现；绝对量级已移交 GG10",
                "Rodrigo-Carranza 2020 Front Physiol 11:573660 "
                "doi:10.3389/fphys.2020.573660 PMID 33071828（n=11，随机交叉）",
                "CALIB",
                sim=f"比值 {ratio_sim:.5f} = (0.95/0.85)^{p.p_v:.4f}",
                pub=f"{G.PUB_RC_MASS_95*100:.2f}/{G.PUB_RC_MASS_85*100:.2f} = {ratio_pub:.5f}",
                tol=f"±{tol:.2f}",
                detail=(f"比值残差 {d_ratio:.2e}。\n"
                        f"⚠⚠ 这个 0 **是按构造恒等的**（p_v 的定义就是这两个点的对数比）"
                        f"⇒ ⛔ 别把 `残差 0.00e+00` 读成「拟合得很好」。它对本事实的"
                        f"文献内容【零证伪力】，剩下的价值是【代码级】的："
                        f"挡住 p_v 被写成除了该比值以外的任何东西。\n"
                        f"⚠ **CALIB**：p_v 就是由这两个点定的 ⇒ 本事实对 p_v "
                        f"【无】独立证伪力，它只声明「模型的强度指数与该文献的比值相容」。\n"
                        f"⭐ 为什么只留比值：α 与 p 在这两个点上【有共模偏置吗】无法由它们自己判定，"
                        f"而**比值**只要偏置是共模的就免疫。⚠ 而「共模」本身是【未测的 ASSUME】"
                        f"⇒ 已记 README U9，⛔ 不是已证事实。\n"
                        f"⚠⚠ 已撤回的断言（留档）：原版写 `sim 85%: 7.400% / 95%: 10.210%` 并"
                        f"与 RC-2020 点估计相等。**该断言已废**：装船系数给出 "
                        f"85% VT2 时 +100 g = {e85*100:.3f}%（见 GG10 为什么）。\n"
                        f"⚠ 被撤回那个数并没有消失：RC-2020 的两个点估计 "
                        f"({G.PUB_RC_MASS_85*100:.2f}% / {G.PUB_RC_MASS_95*100:.2f}%) 仍作为"
                        f"**被证伪口径**保留在 `ALPHA_RC_POINT_ESTIMATE`，并充当 GG10 的具名坏输入。"))


# ======================================================================
# GG3 -- the plate has an INTERIOR optimum (over-stiff is net harmful)
# ======================================================================
def gg3_plate_interior_optimum(p: G.GearParams) -> FactResult:
    n_over = G.plate_term(2.0 * p.lbs_opt, p)
    n_opt = G.plate_term(p.lbs_opt, p)
    n_ref = G.plate_term(p.lbs_ref, p)
    # count sign changes of dG/dLBS on a fixed grid
    grid = [i * p.lbs_opt / 30.0 for i in range(1, 91)]
    signs: List[int] = []
    for lb in grid:
        g = G.d_plate_d_lbs(lb, p)
        s = 1 if g > 0 else (-1 if g < 0 else 0)
        if s and (not signs or signs[-1] != s):
            signs.append(s)
    changes = sum(1 for a, b in zip(signs, signs[1:]) if a != b)
    ok = (changes == 1) and (n_opt > 0.0) and (n_over < 0.0) and abs(n_ref) < 1e-12
    return _abs(ok, "GG3", "碳板刚度存在【内点最优】：过刚是净有害的",
                "Kim et al. 2026 Front Bioeng Biotechnol 14:1797727 "
                "doi:10.3389/fbioe.2026.1797727（三点弯曲 FEA；原文台词=过高 LBS 削弱表现）；"
                "单调性方向另有一手支持：Rodrigo-Carranza 2023 MSSE 55(12):2290-2298 "
                "doi:10.1249/MSS.0000000000003254 PMID 37443458（提高 LBS 改善 RE）",
                "CONFORM",
                sim=(f"dG/dLBS 变号 {changes} 次；G(LBS*=45)={n_opt*100:+.3f}%，"
                     f"G(LBS_ref=15)={n_ref*100:+.3f}%，G(LBS=90)={n_over*100:+.3f}%"),
                pub="恰好 1 次变号；G(LBS=90) 必须 < 0（定性出处见 source）",
                tol="结构性断言，无容差（整数与符号）",
                detail=("⭐ 这是全模块唯一一条【形状】断言：G(x)=G_max·(1−(x−1)²)，"
                        "归一化到参照刚度处为 0。它同时给出两个方向的结果："
                        "LBS<LBS* 变好、LBS>LBS* 变坏。\n"
                        "⚠⚠ 归因禁令（A2-DOMAINS-EXTERNAL §2.5）：本模块的 "
                        "G_max=0.0416 是把 Hoogkamer 4.16% 【整体】记入 plate 通道；"
                        "那份 4.16% 是【中底材料+刚性板+几何】集成系统的效应"
                        "（Kobayashi 2026 meta：板的孤立效应不可分离），g_er 保持 0，"
                        "⛔ 不声称任何拆分。参数名 g_plate_max 只是【通道名】。\n"
                        "⇒ ⛔ 不许把下面的 G(45)=+4.160% 读成「碳板单独贡献 4.16%」—— "
                        "本条声称的是【板】这一件的【形状】（内点最优），"
                        "⛔ 不是它的孤立量级。\n"
                        "⚠ 参数值 LBS*=45 N·m·rad⁻¹ 是 **ASSUME**（本次【未找到】"
                        "LBS 最优值的任何一手定量出处）⇒ 可证伪的是【形状】而不是 LBS* 的数值。\n"
                        "✅ 可检验推论：把一块远刚性于 45 的板装进同一双鞋，经济性必须比"
                        "无板参照鞋更差（≤ −2%）；若实测更好，本条形状断言被证伪。"))


# ======================================================================
# GG4 -- measured foam energy return must fit inside the model's domain
# ======================================================================
def gg4_er_domain(p: G.GearParams) -> FactResult:
    lo_floor = G.PUB_MCC_ER_LO - G.PUB_MCC_ER_LO_SD
    hi_ceil = G.PUB_MCC_ER_HI + G.PUB_MCC_ER_HI_SD
    ok = (p.er_ref <= lo_floor) and (hi_ceil <= p.er_max) and (p.er_max <= 100.0)
    return _abs(ok, "GG4", "实测泡沫回弹率必须落在模型的可容许域内",
                "McCulloch, Delp & Kuhl 2026 Eng Comput 42(5):175 "
                "doi:10.1007/s00366-026-02398-y PMID 42724219"
                "（应变率 0.25 s⁻¹；ER 83.3±1.5% vs 88.9±1.8%；压缩模量 268±16 / 299±29 kPa；"
                "有效泊松比 ≈ 0）",
                "CONFORM",
                sim=f"er_ref={p.er_ref:.1f}% ≤ {lo_floor:.1f}%  且  "
                    f"{hi_ceil:.1f}% ≤ er_max={p.er_max:.1f}%",
                pub=f"ER 低值 {G.PUB_MCC_ER_LO}±{G.PUB_MCC_ER_LO_SD}% / "
                    f"高值 {G.PUB_MCC_ER_HI}±{G.PUB_MCC_ER_HI_SD}%",
                tol="域包含（区间关系，无点容差）+ er_max ≤ 100%",
                detail=("这条不许模型把一双【真实被测过的鞋】排除在外，也不许声明一个"
                        "非物理的上限。\n"
                        "⚠ g_er 保持 0 且【不拟合】：Hoogkamer 的 4.16% 是复合效应，"
                        "把它拆成「板多少、泡棉多少」需要本模块没有的测量 ⇒ "
                        "本节只做【域检查】，⛔ 不产生任何 ER→RE 的定量预测。"))


# ======================================================================
# GG5 -- the NON-CIRCULAR round trip: economy % -> threshold speed
# ======================================================================
def gg5_re_to_speed(p: G.GearParams) -> FactResult:
    """Two published numbers from two DIFFERENT studies:
        (a) delta_re  = 4.16%  (Hoogkamer 2018, n=18, mass-matched)
        (b) d(vLT2)   = +0.5..+0.6 km/h (Alexe 2026, synthesis of 14 studies)
    The model maps (a) -> an IMPLIED vLT2 interval and asks whether that interval
    is a plausible trained-runner threshold speed.  Neither number was fitted.
    """
    delta = p.hoog_delta
    lo = G.implied_vlt2_kmh(delta, G.PUB_ALEXE_VLT2_LO)
    hi = G.implied_vlt2_kmh(delta, G.PUB_ALEXE_VLT2_HI)
    WIN_LO, WIN_HI = 11.0, 15.0
    ok = (lo >= WIN_LO) and (hi <= WIN_HI)
    # forward direction, at the declared reference speed
    v = p.ref_vlt2_kmh * 1000.0 / 60.0
    dv = G.speed_gain(v, delta) * 60.0 / 1000.0
    in_band = (G.PUB_ALEXE_VLT2_LO - 1e-9) <= dv <= (G.PUB_ALEXE_VLT2_HI + 1e-9)
    return _abs(ok and in_band, "GG5",
                "★ 经济性 % → 阈值速度（两条【互不相干】的文献对拍）",
                "delta_re: Hoogkamer 2018 doi:10.1007/s40279-017-0811-2（n=18，质量配对）｜"
                "d(vLT2): Alexe et al. 2026 BMC SSMR 18(1):290 "
                "doi:10.1186/s13102-026-01721-w PMID 42071214（14 研究综述）",
                "REPRO",
                sim=f"由 delta_re={delta*100:.2f}% 反解出隐含 vLT2 ∈ "
                    f"[{lo:.2f}, {hi:.2f}] km/h（正向：@12 km/h ⇒ d(vLT2)=+{dv:.3f} km/h）",
                pub=f"d(vLT2) = +{G.PUB_ALEXE_VLT2_LO:.1f} 到 +{G.PUB_ALEXE_VLT2_HI:.1f} km/h",
                tol=f"隐含区间必须落在训练者阈值速度窗 [{WIN_LO:.1f}, {WIN_HI:.1f}] km/h 内",
                detail=(f"关系式 dv = v·delta/(1−delta) ⇒ v = dv·(1−delta)/delta，"
                        f"无自由参数。\n"
                        f"⭐ 非循环性：delta 来自 n=18 的单中心试验，dv 来自 14 篇研究的综述 "
                        f"⇒ 两者不是同一批数据，模型也没被任一个标定过。\n"
                        f"⚠ **本条最脆弱的一环**：窗口 [{WIN_LO}, {WIN_HI}] km/h 是 **ASSUME**"
                        f"（理由：≈ 训练者 10k–半马阈值配速量级），它只作包含性筛子，"
                        f"⛔ 不是一条测量。故此处【连同隐含区间一起打印】，"
                        f"让读者能换上自己的窗口重判（准则 06：判据会不会恒真）。\n"
                        f"✅ 两个方向都会红：delta=1.0%（「其实没效果」派）⇒ 隐含 vLT2 = "
                        f"{G.implied_vlt2_kmh(0.010, 0.5):.1f} km/h；"
                        f"delta=15%（夸大派）⇒ {G.implied_vlt2_kmh(0.150, 0.5):.2f} km/h。"
                        f"两者都掉出窗口。"))


# ======================================================================
# GG6 -- RE and GCT are NOT related by one slope (so GCT is not a proxy)
# ======================================================================
def gg6_not_one_slope(p: G.GearParams) -> FactResult:
    data = list(p.needles)
    errs: List[Tuple[str, float]] = []
    for i in range(len(data)):
        others = [d for j, d in enumerate(data) if j != i]
        (_, x1, _, y1), (_, x2, _, y2) = others[0], others[1]
        slope = (y2 - y1) / (x2 - x1)
        pred = y1 + slope * (data[i][1] - x1)
        errs.append((data[i][0], abs(pred - data[i][3])))
    worst_name, worst = max(errs, key=lambda t: t[1])
    ok = worst > p.loo_tol_pp
    return _abs(ok, "GG6", "RE↔GCT 不能被【单一斜率】联系起来（GCT 不能当代理）",
                "Needles, Kim & Grabowski 2026 EJAP 126(8):4507-4519 "
                "doi:10.1007/s00421-026-06257-y PMID 42191900（n=17；15/17 km/h；"
                "RE +2.1/2.3/1.9%，腿刚度 +6.1/4.5/8.9%，GCT +1.5/2.2/2.3%）",
                "CONFORM",
                sim=f"留一预测的最大误差 = {worst:.2f} pp（最差是 {worst_name}）",
                pub=f"若存在单一斜率，留一误差应为 0（容差 {p.loo_tol_pp:.2f} pp）",
                tol=f"断言 误差 > {p.loo_tol_pp:.2f} pp",
                detail=("逐鞋：由另两双拟合 dGCT = a + b·dRE，预测第三双。\n"
                        + "\n".join(f"    {n}: |pred − actual| = {e:.2f} pp" for n, e in errs)
                        + "\n⭐ 结论（可证伪的否定式）：三双 AFT 鞋的 RE 增益"
                          "**不能**由 GCT 的单一线性耦合解释 —— 也就是说 "
                          "GCT 不是 RE 的代理量（准则 16：能直接量就别用代理）。\n"
                          "⚠ 数据只有 n=3 个条件 ⇒ 这是【一个实例族】的证伪，"
                          "⛔ 不能推广成「任何机械协变量都不行」。"))


# ======================================================================
# GG7 -- the mass channel is not the material channel
# ======================================================================
def gg7_mass_vs_material(p: G.GearParams) -> FactResult:
    """Ordinary (pre-2017 style) shoes sit in the LOW-GAIN corner of the LBS
    curve; the super-shoe effect requires reaching the optimum.  This is the
    model's explanation of the historical null (Divert 2008: significant mass
    effect, NO shoe effect on oxygen consumption)."""
    lb1, lb2 = p.ordinary_lbs
    pmm = replace(p, mass_matched=True)         # Divert-style: mass controlled
    s_a = G.Shoe("ordinary-A", 290.0, lb1, 24.0, 55.0, False)
    s_b = G.Shoe("ordinary-B", 290.0, lb2, 26.0, 57.0, False)
    d_ord = abs(G.re_gain(s_a, pmm) - G.re_gain(s_b, pmm))
    d_super = G.PUB_HOOG_NP_NS
    ratio = d_ord / d_super
    ok = (d_ord > 1e-9) and (ratio <= 0.25)
    return _abs(ok, "GG7", "质量通道 ≠ 材料通道：普通鞋对经济性的差异必须很小",
                "Divert et al. 2008 Int J Sports Med 29(6):512-518 "
                "doi:10.1055/s-2007-989233 PMID 18027308"
                "（显著的质量效应，但氧耗上【无】鞋效应）",
                "CONFORM",
                sim=f"普通鞋对 (LBS {lb1:.0f} vs {lb2:.0f}, 质量配对) 差 "
                    f"{d_ord*100:.3f}%  =  超级跑鞋效应 {d_super*100:.2f}% 的 {ratio:.3f} 倍",
                pub="> 0 且 ≤ 0.25（若普通鞋对也很大，则与 Divert 的零结果矛盾）",
                tol="比值 ∈ (0, 0.25]",
                detail=("⭐ 这条同时挡住两个相反的错误方向：\n"
                        "  ① 「材料通道根本不存在」（比值=0）—— 与 Hoogkamer/RC2023 矛盾 \n"
                        "  ② 「普通鞋也在最优点附近」（比值很大）—— 与 Divert 的零结果矛盾 \n"
                        "⚠ Divert 2008 是 2017 年前的【历史零结果】，本模型不把它当作"
                        "「材料无效」的证据，而把它读成「那时的对比落在 LBS 曲线的低增益角」。\n"
                        "⚠ 这正是准则 02 提醒的：一个**在本模型下**为真的说法"
                        "（0.79% 差异确实很小）⛔ 不等于**文献声称过**这个 0.79%。"))


# ======================================================================
# GG8 -- sole thickness does not buy running economy
# ======================================================================
def gg8_stack_buys_nothing(p: G.GearParams) -> FactResult:
    s0, s0t = G.DEMO_SHOES[G.CLASS_S0], G.DEMO_SHOES["S0t"]
    delta = G.re_gain(s0, p) - G.re_gain(s0t, p)   # mass-matched by construction
    slope = G.stack_term(1.0, p)                   # per mm, economy axis
    tol = 0.02
    ok = (abs(delta) <= tol) and (slope >= -1e-12) and (slope <= tol)
    return _abs(ok, "GG8", "★ 鞋底变厚【买不到】经济性（厚底的历史收益在别处）",
                "Kettner, Krapp & Stein 2026 Sports Med Open 12(1):51 "
                "doi:10.1186/s40798-026-01020-1 PMID 42056640（仅一项研究测了 RE，"
                "无显著效应；厚底 ↑ 支撑时间、↓ 载荷率；证据确定性低）｜"
                "Alexe 2026 BMC SSMR 18:290（碳纤维鞋垫：无经济性收益）",
                "CONFORM",
                sim=f"厚度项斜率 = {slope:+.4f} /mm；S0 vs S0t（仅厚度不同，质量配对）"
                    f" delta_re = {delta*100:+.4f}%",
                pub=f"|效应| ≤ {tol*100:.1f}%（无显著效应）",
                tol=f"|delta_re| ≤ {tol:.2f}",
                detail=("⭐⭐ 这条直接【禁止】用户前提的一种读法： "
                        "「前期穿厚底无碳板 ⇒ 先拿到一份经济性收益」在本模型下 "
                        "**收益恰好为 0**。厚底在【损伤/负荷轴】上有签名（见 README 的"
                        "未裁冲突），但在【经济性轴】上没有 —— 两个轴⛔ 不许互换。\n"
                        "⚠⚠ 归因禁令（A2-DOMAINS-EXTERNAL §2.5）：本模块的 "
                        "G_max=0.0416 是把 Hoogkamer 4.16% 【整体】记入 plate 通道；"
                        "那份 4.16% 是【中底材料+刚性板+几何】集成系统的效应"
                        "（Kobayashi 2026 meta：板的孤立效应不可分离），g_er 保持 0，"
                        "⛔ 不声称任何拆分。参数名 g_plate_max 只是【通道名】。\n"
                        "⇒ ⛔ 不许把本条读成「【几何】独立于该系统的效应量」—— "
                        "本条声称的是【厚度/几何】这一件的【轴归属】"
                        "（经济性轴上恰好为 0），⛔ 不是它的孤立量级。\n"
                        "⚠ 证据强度：Kettner 自己写 'certainty of evidence was low' "
                        "且只有 1 项研究测了 RE ⇒ 本条的 tol 取得较宽（2%），"
                        "它证伪的是【大效应】，⛔ 不是「任何效应」。"))


# ======================================================================
# GG9 -- the shoe is actually WIRED into A3's dynamics (principle 09)
# ======================================================================
def gg9_wired_into_a3(p: G.GearParams) -> FactResult:
    if G.M is None:
        return _err("GG9", "鞋接线进 A3 动力学（接线≠生效）", "docs/marathon/sim/model.py",
                    "REPRO",
                    f"A3 不可导入 ⇒ 本事实【没跑】: {G.A3_IMPORT_ERROR} "
                    f"（没跑 ≠ 通过；rc=2）")
    loads = G.a3_synthetic_loads(seed=7, base=60.0)
    ctl_ref = G.a3_ctl_steady(loads, 1.0)
    delta = G.re_gain(G.DEMO_SHOES[G.CLASS_S1], p)
    c = 1.0 - delta
    if p.wire == "off":
        c = 1.0
    elif p.wire == "inverted":
        c = 1.0 + delta
    ctl_shoe = G.a3_ctl_steady(loads, c)
    pred = c * ctl_ref
    rel = abs(ctl_shoe - pred) / max(abs(pred), 1e-12)
    rel_drop = (ctl_ref - ctl_shoe) / ctl_ref
    drop_tol = 1e-9
    ok = (rel < drop_tol) and (ctl_shoe < ctl_ref) and (abs(rel_drop - delta) < drop_tol)
    return _abs(ok, "GG9", "鞋确实接进了 A3 的动力学（不是「接口存在」而是「数字变了」)",
                "docs/marathon/sim/model.py `impulse_response`（A3，只读导入）+ 本模块 "
                "`loads_with_shoe`（唯一耦合点：w_t → c_shoe·w_t）",
                "REPRO",
                sim=f"CTL {ctl_ref:.6f} → {ctl_shoe:.6f}（降 {rel_drop*100:.4f}%，"
                    f"delta_re={delta*100:.4f}%）；与 c·CTL 的相对差 {rel:.2e}",
                pub="CTL 必须严格下降，且降幅 == delta_re（A3 的 impulse_response "
                    "对负载是线性的 ⇒ 该等式无自由参数）",
                tol=f"相对差 < {drop_tol:.0e}（浮点级）",
                detail=(f"载荷序列：A3 自己的 synthetic_history(seed=7, base=60.0)，"
                        f"{len(loads)} 天。\n"
                        f"⭐ 准则 09「接线 ≠ 生效」：本事实量的不是「有没有那个函数」，"
                        f"而是【被消费的数字真的变了没有】。\n"
                        f"⭐ 同时它给出了 GOAL §6 R2 的第三个可测差别（FD3）："
                        f"配速不变时，A2 的 42 d CTL 应下降 {delta*100:.2f}%。"))


# ======================================================================
# GG10 -- the 3rd REPRO: an OUT-OF-SAMPLE prediction of the mass channel
# ======================================================================
def gg10_mass_out_of_sample(p: G.GearParams) -> FactResult:
    """PRE-REGISTERED in README §10 at 2026-10-16 13:15:46, BEFORE any fetch.

    Source (the TEST, ⛔ never fitted): Coifman, Kram & Riemer 2024,
      Appl Ergon 114:104109, PMID 37659891 -- n=15 (7F,8M), 3 m/s, lead mass
      300-1350 g on the foot/thigh/shank.  Different lab, year, protocol,
      sample and mass range from every source used to fit anything here.
      ⚠ ATTRIBUTION FIX (2026-10-16): the first draft called this
      "Rodrigo-Carranza 2024" by confusing the surname of the OTHER mass paper.
      Re-read first-hand: authorString = "Coifman I, Kram R, Riemer R."  The
      identifier was PUB_RC24_* and is now PUB_COIF24_*.
      Verbatim: "Per 1000 g of added mass per leg, gross metabolic power
      increased by approximately 16% (foot) and 11% (shank) for females which
      was slightly greater than the 11% and 8% increases for males".

    ANCHOR (⛔ a DIFFERENT source, so this is not circular): Franz et al. 2012,
      PMID 22367745 -- "~1% for each 100 g added per foot".  Fit on Franz,
      tested on Coifman 2024.

    Criterion: |pred - obs| <= PUB_GEAR_INDEP_TOL_PP (0.030), the PRE-REGISTERED
      fallback tolerance; the source reports no dispersion.

    ⚠ DECLARED BLINDNESS (asserted green in run_gear --selftest, not just said
      here): with a +-3.0 pp fallback, this fact CANNOT detect "no mass effect"
      -- alpha_mass=0 predicts 0.000% and |0 - 1.10| = 1.10 pp stays GREEN.
      Its falsification power is MAGNITUDE-level (the 7x error), not sign-level.
    """
    tol = G.PUB_GEAR_INDEP_TOL_PP
    pred = G.mass_term(100.0, G.PUB_COIF24_VREL, p)
    obs_m = G.PUB_COIF24_FOOT_PCT_PER_1000G_M / 10.0     # per 100 g, males
    obs_f = G.PUB_COIF24_FOOT_PCT_PER_1000G_F / 10.0     # per 100 g, females
    d_m, d_f = abs(pred - obs_m), abs(pred - obs_f)
    ok = (d_m <= tol) and (d_f <= tol)
    # secondary / EXPLORATORY (reported, NOT judged -- README §10.3): the linear
    # model extrapolated 10x past anything a shoe can weigh.
    pred_1000 = G.mass_term(1000.0, G.PUB_COIF24_VREL, p)
    o1000_m, o1000_f = (G.PUB_COIF24_FOOT_PCT_PER_1000G_M,
                        G.PUB_COIF24_FOOT_PCT_PER_1000G_F)
    return _abs(ok, "GG10", "★ 质量通道的【样本外】预测（预注册判据，先写判据后取数）",
                "TEST = Coifman, Kram & Riemer 2024 Appl Ergon 114:104109 "
                "doi:10.1016/j.apergo.2023.104109 PMID 37659891（n=15，3 m/s，"
                "足部加 300–1350 g）｜"
                "ANCHOR = Franz 2012 MSSE 44(6):1519-1525 PMID 22367745"
                "（逐字：'~1% for each 100 g added per foot'）",
                "REPRO",
                sim=f"+100 g 预测 {pred*100:.3f}%（@v_rel={G.PUB_COIF24_VREL}）",
                pub=f"实测 男 {obs_m*100:.2f}% / 女 {obs_f*100:.2f}%（每 100 g）",
                tol=f"|pred − obs| ≤ {tol*100:.1f} pp（预注册兜底：原文未报离散度）",
                detail=(f"残差：男 {d_m*100:.3f} pp / 女 {d_f*100:.3f} pp —— 都远在容差内。\n"
                        f"⭐ 非循环性：锚点是 Franz 2012，被检的是 Coifman 2024 —— 不同实验室、"
                        f"不同年份、不同方案、不同样本、不同质量区间。⛔ 本事实不含 Hoogkamer 2018 / "
                        f"Alexe 2026 / Kettner 2026 的任何数。\n"
                        f"⚠ 与 RC-2020 的关系必须说准（初稿写成「没用过 RC-2020」，那是错的）："
                        f"本事实⛔ 不含 RC-2020 的【量级】（那正是它检出的 7.4x 错），"
                        f"但它**继承了 RC-2020 的【比值】** p_v 用于把锚点从 v_rel=0.85 缩放到 0.80 —— "
                        f"pred = 0.01·(0.80/0.85)^p_v。⚠ 该缩放对结论不敏感：p_v ∈ {{0, 1, 2.894}} "
                        f"分别给 1.000% / 0.941% / 0.839%，残差 0.100 / 0.159 / 0.261 pp，全都远在 "
                        f"3.0 pp 内 ⇒ 本事实证伪的是【量级】，⛔ 不是【指数】。\n"
                        f"⭐⭐ 它抓到的真缺陷（这是本事实存在的理由）：原实现把 alpha_mass "
                        f"锚在 RC-2020 的**点估计** 7.40%/100 g 上 ⇒ 高估约 7.4x。"
                        f"换成旧锚点后本事实立刻变红（见 --selftest 的第一条 GG10 注入）。"
                        f"根因 = 拿【一个试验的点估计】当【通用量级】的校准目标：旁边有两条独立研究"
                        f"说 ~1%（Franz 2012；本事实的被测方 Coifman 2024 男 1.10%）⇒ RC-2020 的 "
                        f"7.40% 是三条里的离群值。\n"
                        f"⛔⛔ 本条初稿写过一条【已撤回】的理由：「RC-2020 由其报告 SD (0.29/0.27, "
                        f"n=11) 算得的 95% CI ≈ [1.36, 13.44] pp ⇒ 它其实不排斥 ~1%」。数算对了、"
                        f"读法错了：下界 1.36 > 1.0 ⇒ 是【排除】（按最保守的 r=0 口径也是；"
                        f"r=0.5 ⇒ [3.12, 11.67]，r=0.9 ⇒ [5.46, 9.32]，只会更窄）。"
                        f"⇒ 它【不构成】换锚点的理由，⛔ 不许再引用；RC-2020 因此被立为"
                        f"【发表冲突的一方】（README §7），⛔ 没有被平均掉。\n"
                        f"⚠ 探索性次判据（只报不判，§10.3 事先就这么定的）：把【线性】外推到 "
                        f"1000 g，模型给 {pred_1000*100:.2f}%，实测男 {o1000_m*100:.1f}% / "
                        f"女 {o1000_f*100:.1f}% ⇒ 男差 {abs(pred_1000-o1000_m)*100:.2f} pp（在容差内）、"
                        f"女差 {abs(pred_1000-o1000_f)*100:.2f} pp（**越界**）。"
                        f"⛔ 本模型没有【性别】这条轴，所以它对女性的偏差无法表达 —— 记为 README U10。"))



FACTS: Tuple[Callable[[G.GearParams], FactResult], ...] = (
    gg0_dimensions,
    gg1_supershoe_re,
    gg2_mass_intensity,
    gg3_plate_interior_optimum,
    gg4_er_domain,
    gg5_re_to_speed,
    gg6_not_one_slope,
    gg7_mass_vs_material,
    gg8_stack_buys_nothing,
    gg9_wired_into_a3,
    gg10_mass_out_of_sample,
)


# ======================================================================
# Named bad inputs.  Every fact MUST appear here (run_gear --selftest enforces
# it), and every injection MUST turn its fact red.
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict[str, object]]] = {
    "GG0": [
        {"unit_overrides": {"alpha_mass": "1"}},        # dropped the 1/g
        {"unit_overrides": {"b_plate": "1"}},           # forgot the reciprocal
        {"unit_overrides": {"c_stack": "1"}},           # dropped the 1/mm
    ],
    "GG1": [
        {"g_plate_max": 0.0},                           # "super-shoes do nothing"
        {"g_plate_max": 0.10},                          # 10% claim
    ],
    "GG2": [
        {"p_v": 0.0},                                   # intensity-independent ⇒ ratio → 1.0
        {"p_v": 1.0},                                   # ratio collapses to 0.95/0.85
        # ⚠ `{"alpha_mass": 0.0}` was REMOVED here on 2026-10-16: GG2 is now
        #   SCALE-FREE, so a scale change is a NO-OP for it (principle 05/06).
        #   Scale blindness is now covered by GG10 -- the fact that caught the
        #   scale error in the first place.
    ],
    "GG3": [
        {"plate_shape": "monotone"},                    # "stiffer is always better"
        {"lbs_ref": 135.0},                             # 参照鞋比最优点还硬 ⇒ 内点最优消失
        {"g_plate_max": 0.0},                           # 没有板效应 ⇒ 「LBS* 更优」不成立
        # ⚠ REMOVED as a bad input: {"lbs_opt": 1e9}.  Scaling the optimum leaves
        # the sign-count grid proportional to lbs_opt, so it is a NO-OP for a
        # SHAPE assertion -- it stayed green and the selftest flagged it.  A
        # scale change cannot falsify a scale-invariant claim (principle 05/06).
    ],
    "GG4": [
        {"er_max": 85.0},                               # ceiling below a real shoe
        {"er_max": 120.0},                              # unphysical ceiling
    ],
    "GG5": [
        {"hoog_delta": 0.010},                          # the skeptic: no real effect
        {"hoog_delta": 0.150},                          # the over-claim
    ],
    "GG6": [
        {"loo_tol_pp": 3.0},                            # tolerance too loose
        {"needles": (("NDF", 2.1, 6.1, 1.5), ("OCS", 2.3, 4.5, 2.2),
                     ("NVN", 1.9, 8.9, 0.8))},          # data forced to be linear
    ],
    "GG7": [
        {"ordinary_lbs": (15.0, 15.0)},                 # material channel removed
        {"lbs_ref": 40.0},                              # ordinary shoes near optimum
    ],
    "GG8": [
        {"c_stack": 0.02},                              # thickness buys economy
        {"c_stack": -0.02},                             # thickness hurts economy
    ],
    "GG9": [
        {"wire": "off"},                                # shoe not applied at all
        {"wire": "inverted"},                           # applied with the wrong sign
    ],
    "GG10": [
        # ⛔ THE FALSIFIED CALIBER ITSELF.  This is not a hypothetical: anchoring
        # alpha_mass on RC-2020's POINT ESTIMATE is exactly what this module did
        # until 2026-10-16, and it over-predicted the mass penalty by ~7.4x.
        # Keeping it here means the falsification stays wired into the self-proof
        # permanently instead of being erased by the fix.
        {"alpha_mass": G.ALPHA_RC_POINT_ESTIMATE},
        {"alpha_mass": G.ALPHA_RC_POINT_ESTIMATE * 10.0},
    ],
}


# ======================================================================
# DECLARED BLIND SPOTS -- injections that MUST stay GREEN.
#
# A blind spot stated only in prose gets ignored, so it is asserted here and
# printed by --selftest.  These are not "passing tests"; they are the places
# where the criterion is structurally unable to be false (principle 06).
# ======================================================================
BLIND_INPUTS: Dict[str, List[Dict[str, object]]] = {
    "GG10": [
        # "there is no mass effect" -- at the pre-registered +-3.0 pp fallback
        # tolerance (the source reports no dispersion), a prediction of 0.000%
        # is only 1.10 pp from the observed 1.10% and therefore stays GREEN.
        # So GG10's power is MAGNITUDE-level, not sign-level.  Stated openly.
        {"alpha_mass": 0.0},
    ],
}


# ======================================================================
# REPRO-3 SEARCH LOG -- README section 10.5 demands that the queries and hit
# counts of BOTH channels be kept, so that "I could not find one" can never be
# asserted off a single degraded pool (principle 07).  The pool WAS degraded
# (wigolo search backend fell back to a single engine), so two independent REST
# channels were used.  These are the exact query strings; the counts below were
# re-read from the same query strings at 2026-10-16 13:21:40 / 13:22:10, so they
# are reproducible rather than remembered.
# ======================================================================
REPRO3_SEARCH_LOG: Dict[str, object] = {
    "why": "wigolo search backend degraded to a single engine -> two independent "
           "REST channels used (principle 07: never conclude 'absent' off one pipe)",
    "channel_1": {
        "name": "Europe PMC REST search (resultType=core -> full abstract)",
        "endpoint": "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
        "queries": [
            {"q": '("added mass" AND "running economy")', "hitCount": 35},
            {"q": '("shoe mass" AND ("running economy" OR "oxygen cost"))',
             "hitCount": 81},
            {"q": '("added mass" AND ("foot" OR "shoe") AND "running")',
             "hitCount": 166},
        ],
        "surfaced_the_test": 'EXT_ID:37659891 -> the pre-registered TEST paper '
                             '(Coifman, Kram & Riemer 2024, Appl Ergon 114:104109)',
        "surfaced_the_anchor": 'EXT_ID:22367745 -> the ANCHOR paper '
                               '(Franz, Wierzbinski & Kram 2012, MSSE 44(6):1519-1525)',
    },
    "channel_2": {
        "name": "Crossref REST works API (independent of Europe PMC)",
        "endpoint": "https://api.crossref.org/works",
        "queries": [
            {"q": "metabolic power added mass lower extremities running",
             "total_results": 3439492,
             "top_hit": "10.1016/j.apergo.2023.104109  <-- the SAME test paper",
             "note": "also surfaced 10.1016/j.apergo.2023.104050, a companion "
                     "paper on the SAME trial (kinematics) -> NOT independent, "
                     "so section 10.2 condition 3 excludes it"},
            {"q": "shoe mass running economy oxygen cost 1% per 100 g",
             "total_results": 3244190,
             "top_hit": "10.3389/fphys.2020.573660 (RC-2020, already used)"},
        ],
        "cross_check": "the test paper was found independently on CHANNEL 2 as "
                       "the top hit for its own title -> the two channels agree",
    },
    "logged_candidate_not_used": {
        "doi": "10.1038/s41598-020-74097-7",
        "title": "Adding carbon fiber to shoe soles may not improve running "
                 "economy: a muscle-level explanation (Sci Rep 2020)",
        "found_on": "channel_2, query 3 ('carbon fiber shoe sole running economy "
                    "muscle-level')",
        "status": "LOGGED ONLY -- a candidate for a future PLATE-channel REPRO. "
                  "It is NOT used by any fact here and it is NOT a claim.",
    },
    "found": True,
    "repro_count": 3,
}


def noop_of(override: Dict[str, object]) -> Dict[str, object]:
    """A NO-OP version of an injection: same keys, values reset to the defaults.

    run_gear --selftest requires every no-op to stay GREEN.  Without that, a red
    under a bad input proves nothing: the fact might be red for every input.
    """
    base = G.GearParams()
    out: Dict[str, object] = {}
    for k, v in override.items():
        if k == "unit_overrides":
            out[k] = {kk: G.SYMBOL_UNITS[kk] for kk in v}
        else:
            out[k] = getattr(base, k)
    return out


def apply_override(p: G.GearParams, override: Dict[str, object]) -> G.GearParams:
    """Pure: returns a NEW GearParams.  No global state is touched, so a bad run
    cannot leak into the control run."""
    return replace(p, **dict(override))


def run_fact(fn: Callable[[G.GearParams], FactResult], p: G.GearParams) -> FactResult:
    return fn(p)
