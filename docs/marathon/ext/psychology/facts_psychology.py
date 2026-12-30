"""
facts_psychology.py -- 心理面（D10）的**可证伪断言**。

每条 fact 是 `check(pp: PsyParams) -> FactResult`，形如
    assert_fact(name, source, simulated, published, tolerance)

状态语义（与 A3 的 `sim/facts.py` 逐字一致）
    PASS  : |sim - published| 在容差内（数值一律**双向**夹逼）
    FAIL  : 超出容差
    SKIP  : 已知前提不满足（绝不静默变成 PASS）
    ERROR : 依赖不可用 / 抛异常（绝不静默变成 PASS）
SKIP 与 ERROR 都会让整轮非绿。见 run_psychology.py。

出处分级
    REPRO  : 本模型输出与**独立**发表的定量关系吻合（无拟合参数）
    CONFORM: 模型遵守一条发表参数/阈值/结构（不等于"复现"）
    CALIB  : 发表值只是**标定锚**（已披露 => 该条不承重）
    PRED   : 本模型作出的**可测预测**（没有文献值，不许伪装成文献值）
    LIMIT  : 本模型的一条**已量化的限制** —— 断言的是"限制确实存在、且幅度是这么多"。
             一旦有人补上缺失的机制，它**会变红**；detail 里逐字写着改写指令。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import model_psychology as R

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
# 发表值常数（**不是**模型输入 —— 它们是**期望**，故不许出现在 PsyParams 里，
#   否则"喂靶"就会去扰动期望、变成假红。喂靶只许扰动**模型输入**。见 apply_override。）
# ----------------------------------------------------------------------
# 两条通路都逐字读过一手正文：
#   通路 A = EuropePMC REST（`/search` 的 core resultType，全是摘要原文）
#   通路 B = EuropePMC fullTextXML（`/<PMCID>/fullTextXML`，正文含表格）
#   ！ A 未收录的刊（如 Int Rev Sport Exerc Psychol）只有通路 B 之外的一次检索，
#     故那两条**已在 detail 里逐个标明"未二次复核"**（不静默当作已核）。
# ======================================================================
PUB_MCCORMICK = "Sports Med 2015 doi:10.1007/s40279-015-0319-6 (PMC4473096)"
PUB_MCCORMICK_SRC = (
    PUB_MCCORMICK + " 逐字: 'Consistent support was found for using imagery, self-talk and "
    "goal setting to improve endurance performance, but it is unclear whether learning "
    "multiple psychological skills is more beneficial than learning one psychological skill. "
    "The results also demonstrated that mental fatigue undermines endurance performance, and "
    "verbal encouragement and head-to-head competition can have a beneficial effect. "
    "Interventions that influenced perception of effort consistently affected endurance "
    "performance.'")
PUB_BF = "Sports Med 2017 doi:10.1007/s40279-016-0552-7 (Brown & Fletcher)"
PUB_BF_SRC = (
    PUB_BF + " 逐字: 'Psychological and psychosocial interventions were shown to enhance "
    "sport performance at post-test (k = 35, n = 997, Hedges' g = 0.57, 95 % CI = 0.22-0.92) "
    "and follow-up assessments (k = 8, n = 189, Hedges' g = 1.16, 95 % CI = 0.25-2.08)'")
PUB_BF_G, PUB_BF_LO, PUB_BF_HI = 0.57, 0.22, 0.92
PUB_BF_FU_G = 1.16
PUB_IRSEP2020 = "Int Rev Sport Exerc Psychol 2020 doi:10.1080/1750984x.2020.1780627"
PUB_IRSEP2020_SRC = (
    PUB_IRSEP2020 + " 逐字: 'The overall effect of imagery interventions was medium in "
    "magnitude with d = 0.431 (95% CI [0.298, 0.563]).'"
    "  ！未二次复核：该刊不在 EuropePMC 收录范围（本轮复检通路返回 0 条）"
    " => 本轮**没有第二条通路**能再读一遍这句话；按未核记，不参与任何判决。")
PUB_IMAGERY_D, PUB_IMAGERY_LO, PUB_IMAGERY_HI = 0.431, 0.298, 0.563
PUB_IRSEP2021 = "Int Rev Sport Exerc Psychol 2021 doi:10.1080/1750984x.2021.1901298"
PUB_IRSEP2021_SRC = (
    PUB_IRSEP2021 + "（27 项研究；goal characteristics 上的证据被逐字写作 'mixed'）"
    "  ！未二次复核：同 PUB_IRSEP2020（该刊不在 EuropePMC）。")
PUB_BB2026 = "Front Psychol 2026 doi:10.3389/fpsyg.2026.1888190 (PMC13472922)"
PUB_BB2026_SRC = (
    PUB_BB2026 + " 逐字（Results）: 'The analysis included 39 effect sizes from 14 study "
    "units. Across basketball-related skill and psychological outcomes, imagery practice "
    "showed a positive overall effect, Hedges' g, 1.08, 95% HDI, 0.65 to 1.52, BF10, 317.67. "
    "The clearest outcome evidence was found for free throw performance, Hedges' g, 0.89, "
    "95% HDI, 0.38 to 1.40, BF10, 13.85.'")
PUB_BB_G, PUB_BB_LO, PUB_BB_HI = 1.08, 0.65, 1.52
PUB_CSAI2 = "Sports (Basel) 2026 doi:10.3390/sports14080334 (PMC13517692)"
PUB_CSAI2_SRC = (
    PUB_CSAI2 + " Table 2 'Primary results for the mean difference between group samples' "
    "逐字（表头 'Group k g n 95% CI p-Value PI Q Tau2 I2 FS Orwin Trim-Fill'）: "
    "'CA 24 -0.52 1993 -0.78, -0.26 <0.01 -1.73, 0.69 152.48 0.32 84.92 849 40 3L' ; "
    "'SA 24 -0.37 1993 -0.61, -0.13 <0.01 -1.44, 0.71 128.34 0.25 82.08 440 21 3L' ; "
    "正文逐字: 'All three CSAI-subscale 95% confidence intervals excluded zero, indicating "
    "statistical significance. While the 95% confidence intervals were significant, the 95% "
    "prediction intervals for ea...' ; 摘要逐字: 'Prediction intervals were wide for all "
    "primary analyses, indicating high variability in future study findings.'")
PUB_CA_G, PUB_SA_G = -0.52, -0.37
PUB_CA_CI_HALF, PUB_CA_TAU2 = 0.26, 0.32
PUB_SA_CI_HALF, PUB_SA_TAU2 = 0.24, 0.25
PUB_CA_PI_HALF, PUB_SA_PI_HALF = 1.21, 1.07
PUB_PI_TOL = 0.10
PUB_MINDFUL = "Front Psychol 2026 doi:10.3389/fpsyg.2026.1875000"
PUB_MINDFUL_SRC = (
    PUB_MINDFUL + " 逐字: 'Mindfulness interventions produced a statistically significant, "
    "moderate effect on athletes' emotion regulation (Hedges' g = 0.81, 95% CI [0.51, 1.11]).'"
    "（7 studies / 273 participants） ！结局是 emotion regulation，不是运动表现。")
PUB_MINDFUL_G, PUB_MINDFUL_LO, PUB_MINDFUL_HI = 0.81, 0.51, 1.11
PUB_EJP2019 = "Eur J Pain 2019 doi:10.1002/ejp.1335"
PUB_EJP2019_SRC = (
    PUB_EJP2019 + " 逐字（Results）: 'The two athlete groups had lower pain ratings than "
    "non-athletes. However, strength athletes had higher heat-pain threshold than endurance "
    "athletes, whereas endurance athletes had higher heat-pain tolerance and stronger CPM "
    "than strength athletes and lower fear of pain levels.'（19 耐力/17 力量/17 对照）")
PUB_BEIJING2026 = "Front Sports Act Living 2026 doi:10.3389/fspor.2026.1765908"
PUB_BEIJING2026_SRC = (
    PUB_BEIJING2026 + "（n=542 北京马拉松：自我效能经**流畅**中介影响**主观**表现；"
    "！只给结构、无效应量，且结局是主观表现 => 只能当结构依据，不当数值锚）")
PUB_NG1999 = ("Ng, Harada & Russell 1999 ICML 'Policy invariance under reward "
              "transformations' doi:10.1016/b978-1-55860-612-8.50140-4")
PUB_A4 = "docs/marathon/A4-abstractions.md"
PUB_A4_L5 = PUB_A4 + " L5 MDP/强化学习（:77）与 L5 能力表（:150）"
PUB_A4_L8 = PUB_A4 + " L8 贝叶斯/分层模型（:104）与 L8 能力表（:153）"
PUB_A3 = "docs/marathon/sim/model.py (A3，只读)"
PUB_A2 = "docs/marathon/A2-ontology-units.md"
PUB_A2_CTL = PUB_A2 + " §3 判据（:144）：控制量 = 「教练/运动员能在事前下决定」的量"


# ======================================================================
# P1 -- 意象的标定锚落在发表 CI 内                CALIB
# ======================================================================
def p1_imagery_anchor_in_published_ci(pp: R.PsyParams) -> FactResult:
    sid, name = "P1", "imagery_dose_anchor_lies_inside_published_ci"
    tier, src = "CALIB", PUB_IRSEP2020_SRC
    try:
        g = R.skill_gain("imagery", pp)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    inside = PUB_IMAGERY_LO <= g <= PUB_IMAGERY_HI
    s = (f"skill_gain(imagery, n_psy_ses={pp.n_psy_ses}) = {g:.5f} ; published "
         f"d={PUB_IMAGERY_D} [{PUB_IMAGERY_LO}, {PUB_IMAGERY_HI}] ; inside={inside}")
    if inside:
        return _ok(sid, name, src, tier, f"{g:.5f}", f"{PUB_IMAGERY_D} [{PUB_IMAGERY_LO}, "
                   f"{PUB_IMAGERY_HI}]", "落在 CI 内（区间判据）",
                   s + "  ⭐ 读数：参考剂量 n_psy_ses=6 落在 d_min=1 与 d_sat=8 之间 =>"
                       " 该点由**分段线性插值**给出，不是直接抄 e_max；"
                       "把剂量压到阈值之下（喂靶 1.0）=> 0.0 落在 CI **之外** => 本条会红。")
    return _bad(sid, name, src, tier, f"{g:.5f}",
                f"{PUB_IMAGERY_D} [{PUB_IMAGERY_LO}, {PUB_IMAGERY_HI}]",
                "落在 CI 内（区间判据）", s + "  => 参考剂量下的增益掉出发表 CI。")


# ======================================================================
# P2 -- 多技能「次可加」规则**低估**更宽的一类干预        LIMIT
# ======================================================================
def p2_max_rule_under_predicts_broader_class(pp: R.PsyParams) -> FactResult:
    sid, name = "P2", "max_rule_composite_lands_in_post_test_band_but_below_it"
    tier, src = "LIMIT", PUB_BF_SRC + " ; " + PUB_MCCORMICK_SRC
    retires = ("把多技能规则换成可加（`multi_skill_rule='sum'`，或给模型一条技能间"
               "协同项）时，合成值会跳出 [0.22, 0.92] 或越过 0.57 => 本条变红。")
    try:
        comp = R.multi_skill_gain(R.SKILLS, pp)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    in_band = PUB_BF_LO <= comp <= PUB_BF_HI
    below_mid = comp < PUB_BF_G
    below_fu = comp < PUB_BF_FU_G
    ok = in_band and below_mid and below_fu
    s = (f"composite=max(imagery,selftalk,goalset)={comp:.5f} ; BF 2017 post-test "
         f"g={PUB_BF_G} [{PUB_BF_LO}, {PUB_BF_HI}] follow-up g={PUB_BF_FU_G} ; "
         f"in_band={in_band} below_mid={below_mid} below_followup={below_fu}")
    if ok:
        return _ok(sid, name, src, tier, f"{comp:.5f}",
                   f"post-test {PUB_BF_G} [{PUB_BF_LO}, {PUB_BF_HI}] ; follow-up {PUB_BF_FU_G}",
                   "落在带内且**严格低于**中点", s +
                   "  ⚠ 这是一条**限制**，不是吻合：本模型把三种心理技能合成为**单一最大值**"
                   "（因为 McCormick 2015 逐字说『unclear whether learning multiple "
                   "psychological skills is more beneficial than learning one』）=>"
                   " 任何『多技能叠加』的干预都会被本模型**系统性低估**；"
                   "⚠ 而 BF 2017 的合成对象是**心理/社会心理干预总体**（含动机访谈、"
                   "教练培训等本模型没有的通道）=> 两个集合**不相等**，"
                   "本条只断言『落在带内、且低于中点』，不假装复现了 0.57。", retires)
    return _bad(sid, name, src, tier, f"{comp:.5f}",
                f"post-test {PUB_BF_G} [{PUB_BF_LO}, {PUB_BF_HI}]",
                "落在带内且严格低于中点",
                s + "  => 合成值越出带/越过中点（按 self_retires_when 处理）。", retires)


# ======================================================================
# P3 -- 知觉努力（RPE）是心理技能效应的**唯一**通路        REPRO
# ======================================================================
def p3_rpe_mediation_sole_route(pp: R.PsyParams) -> FactResult:
    sid, name = "P3", "rpe_mediation_is_the_sole_route"
    tier, src = "REPRO", PUB_MCCORMICK_SRC
    try:
        open_pp = R.dataclasses.replace(pp, rpe_channel_open=True)
        shut_pp = R.dataclasses.replace(pp, rpe_channel_open=False)
        g_open = R.multi_skill_gain(["imagery"], open_pp)
        g_shut = R.multi_skill_gain(["imagery"], shut_pp)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    leak = abs(g_shut) <= 1e-15
    ok = (g_open > 0.0) and leak
    s = (f"通道开: gain('imagery')={g_open:.5f}（>0）; 通道关: {g_shut:.3e}"
         f"（必须**恰好** 0，容差 1e-15）; bypass_gain={pp.rpe_bypass_gain}")
    if ok:
        return _ok(sid, name, src, tier, f"open={g_open:.5f} / shut=0", "shut 必须恰好 0",
                   "1e-15（双侧）", s +
                   "  ⭐ 这条把 McCormick 2015 逐字句『Interventions that influenced "
                   "perception of effort consistently affected endurance performance』"
                   "变成一个**双向**断言：关掉通道时效应**不是变小，是恰好为零**；"
                   "而旁路旋钮非零时必须**泄漏**（见 --selftest 的旁路探针）。")
    return _bad(sid, name, src, tier, f"open={g_open:.5f} shut={g_shut:.3e}",
                "shut 必须恰好 0", "1e-15（双侧）", s + "  => 通道并非唯一通路。")


# ======================================================================
# P4 -- 三技能：全为正 · 两两不等 · 合成**严格小于**求和        REPRO
# ======================================================================
def p4_three_skills_positive_distinct_subadditive(pp: R.PsyParams) -> FactResult:
    sid, name = "P4", "three_skills_positive_pairwise_distinct_and_subadditive"
    tier, src = "REPRO", PUB_MCCORMICK_SRC
    try:
        parts = [R.skill_gain(s, pp) for s in R.SKILLS]
        comp = R.multi_skill_gain(R.SKILLS, pp)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    pos = all(p > 0.0 for p in parts)
    uniq = len(set(round(p, 12) for p in parts)) == len(parts)
    sub = comp < sum(parts) - 1e-12
    rule_max = abs(comp - max(parts)) <= 1e-15
    ok = pos and uniq and sub and rule_max
    s = (f"gains={['%.5f' % p for p in parts]} ; composite={comp:.5f} sum={sum(parts):.5f}")
    if ok:
        return _ok(sid, name, src, tier, f"comp={comp:.5f} < sum={sum(parts):.5f}",
                   "三者皆正 · 两两不等 · comp == max(parts)", "1e-12（严格不等号）",
                   s + "  ⭐ McCormick 2015 对『多技能是否优于单技能』逐字说 unclear =>"
                       " 本模型押**次可加**（comp == max，严格小于 sum）。"
                       "这是一条**可证伪**的预测：喂靶把规则改成 sum 即红（见 BAD_INPUTS）。")
    return _bad(sid, name, src, tier, s, "三者皆正 · 两两不等 · comp == max(parts)",
                "1e-12（严格不等号）", s + "  => 三技能结构被破坏。")


# ======================================================================
# P5 -- 心理疲劳：方向为负 **且** 有阈值        REPRO
# ======================================================================
def p5_mental_fatigue_negative_and_threshold(pp: R.PsyParams) -> FactResult:
    sid, name = "P5", "mental_fatigue_is_negative_and_has_a_threshold"
    tier, src = "REPRO", PUB_MCCORMICK_SRC
    try:
        dr = pp.drs()["mentalfatigue_loss"]
        i0 = R.perf_index(R.dataclasses.replace(pp, mf_pre_min=0.0))
        i_thr = R.perf_index(R.dataclasses.replace(pp, mf_pre_min=dr.d_min))
        i_ref = R.perf_index(pp)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    negative = i_ref < i0
    thr_identity = abs(i_thr - i0) <= 1e-15
    pol_neg = dr.polarity == -1
    ok = negative and thr_identity and pol_neg
    s = (f"perf(mf=0)={i0:.6f} ; perf(mf={dr.d_min})={i_thr:.6f} ; "
         f"perf(mf={pp.mf_pre_min})={i_ref:.6f} ; polarity={dr.polarity} "
         f"e({pp.mf_pre_min})={dr.e(pp.mf_pre_min):.4f}")
    if ok:
        return _ok(sid, name, src, tier, f"{i_ref:.5f} < {i0:.5f}",
                   "逐字 'mental fatigue undermines endurance performance'",
                   "严格不等号 + 阈值处 1e-15",
                   s + "  ⭐ 两条腿都断言：① 方向为**负**（严格）；② 剂量落在 d_min 处"
                       "**逐位等于**零剂量（阈值恒等）。喂靶把 polarity 翻正 => 方向腿红；"
                       "把 mf_pre_min 压到 0 => 方向腿红。")
    return _bad(sid, name, src, tier, s,
                "逐字 'mental fatigue undermines endurance performance'",
                "严格不等号 + 阈值处 1e-15", s + "  => 方向或阈值不成立。")


# ======================================================================
# P6 -- 口头鼓励 与 头对头：两个**独立**的正通道        CONFORM
# ======================================================================
def p6_verbenc_and_headtohead_positive_distinct(pp: R.PsyParams) -> FactResult:
    sid, name = "P6", "verbal_encouragement_and_head_to_head_are_positive_and_distinct"
    tier, src = "CONFORM", PUB_MCCORMICK_SRC
    try:
        drs = pp.drs()
        g_ve = drs["verbenc_gain"].e(1.0)
        g_h2h = drs["headtohead_gain"].e(1.0)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = (g_ve > 0.0) and (g_h2h > 0.0) and abs(g_ve - g_h2h) > 1e-12
    s = (f"verbenc_gain.e(1)={g_ve:.5f} ; headtohead_gain.e(1)={g_h2h:.5f} ; "
         f"两者是否相等={abs(g_ve - g_h2h) <= 1e-12}")
    if ok:
        return _ok(sid, name, src, tier, f"ve={g_ve:.5f} h2h={g_h2h:.5f}",
                   "逐字 'verbal encouragement and head-to-head competition can have a "
                   "beneficial effect'（只给方向）", "两通道皆 > 0 且不等",
                   s + "  ⚠ 幅度是 PRED（该综述**没有**独立效应量）=> 本条只断言"
                       "『两个方向为正、且不是一个通道』。头对头的**博弈机制**"
                       "（对手存在如何改变配速）在 D11 包里被重新处理。")
    return _bad(sid, name, src, tier, s, "两通道皆 > 0 且不等", "两通道皆 > 0 且不等",
                s + "  => 通道被抹平或归零。")


# ======================================================================
# P7 -- 比赛内线索 > 外部言语线索（比值带）        PRED
# ======================================================================
def p7_competition_cue_ratio_band(pp: R.PsyParams) -> FactResult:
    sid, name = "P7", "head_to_head_to_verbal_ratio_in_band_1p2_to_2p0"
    tier, src = "PRED", (PUB_MCCORMICK_SRC + "  ；本比值**无**文献值 —— 它是本模型的可测预测"
                         "（若将来有人做出『头对头 vs 口头鼓励』的直接对照，"
                         "该实验即可证伪本条）。")
    try:
        drs = pp.drs()
        g_ve = drs["verbenc_gain"].e(1.0)
        g_h2h = drs["headtohead_gain"].e(1.0)
        ratio = g_h2h / g_ve if g_ve else float("nan")
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = (g_ve > 0.0) and (1.2 <= ratio <= 2.0)
    s = f"h2h/ve = {g_h2h:.5f}/{g_ve:.5f} = {ratio:.4f} ; 预测带 [1.2, 2.0]"
    if ok:
        return _ok(sid, name, src, tier, f"{ratio:.4f}", "PRED 带 [1.2, 2.0]",
                   "带判据（双侧）",
                   s + "  ⭐ 可测预测：**同场对手**的存在比**场外口头鼓励**更有效，"
                       "且幅度比预期在 1.2x ~ 2.0x。判据双向：带下界防"
                       "『两者等价』，带上界防『头对头压倒一切』。")
    return _bad(sid, name, src, tier, f"{ratio:.4f}", "PRED 带 [1.2, 2.0]",
                "带判据（双侧）", s + "  => 比值越出预测带。")


# ======================================================================
# P8 -- 项目类型改变疼痛画像的**四个方向**        CONFORM
# ======================================================================
def p8_sport_type_pain_directions(pp: R.PsyParams) -> FactResult:
    sid, name = "P8", "endurance_vs_strength_pain_directions_match_published"
    tier, src = "CONFORM", PUB_EJP2019_SRC
    try:
        e = R.pain_profile("endurance", pp)
        s_ = R.pain_profile("strength", pp)
        c = R.pain_profile("control", pp)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    c1 = s_["HPT"] > e["HPT"]          # 逐字: strength higher heat-pain THRESHOLD
    c2 = e["HPTol"] > s_["HPTol"]      # 逐字: endurance higher heat-pain TOLERANCE
    c3 = e["CPM"] > s_["CPM"]          # 逐字: endurance stronger CPM
    c4 = e["fear"] < s_["fear"]        # 逐字: endurance lower fear of pain
    c5 = e["pain"] < c["pain"] and s_["pain"] < c["pain"]   # 逐字: both athletes lower ratings
    ok = c1 and c2 and c3 and c4 and c5
    s = (f"HPT str>end:{c1} (s={s_['HPT']:.2f} e={e['HPT']:.2f}) ; "
         f"HPTol end>str:{c2} (e={e['HPTol']:.2f} s={s_['HPTol']:.2f}) ; "
         f"CPM end>str:{c3} (e={e['CPM']:.2f} s={s_['CPM']:.2f}) ; "
         f"fear end<str:{c4} (e={e['fear']:.2f} s={s_['fear']:.2f}) ; "
         f"pain 双低于对照:{c5} (e={e['pain']:.2f} s={s_['pain']:.2f} c={c['pain']:.2f})")
    if ok:
        return _ok(sid, name, src, tier, "5/5 方向一致", "Results 段逐字（四个方向 + 双低）",
                   "方向判据（严格不等号）",
                   s + "  ⭐ 四个方向**全部逐字**出自同一段 Results（不是只挑一个方向）："
                       "『strength athletes had higher heat-pain threshold than endurance "
                       "athletes, whereas endurance athletes had higher heat-pain tolerance "
                       "and stronger CPM than strength athletes and lower fear of pain "
                       "levels』+『The two athlete groups had lower pain ratings than "
                       "non-athletes』。⚠ **幅度全是 PRED**（该文 n=19/17/17，未给可比的"
                       "标准化效应量）=> 本条只断言方向。")
    return _bad(sid, name, src, tier, "方向不一致",
                "Results 段逐字（四个方向 + 双低）", "方向判据（严格不等号）",
                s + "  => 疼痛画像被改动/翻转。")


# ======================================================================
# P9 -- 正念的标定锚落在发表 CI 内        CALIB
# ======================================================================
def p9_mindfulness_anchor_in_published_ci(pp: R.PsyParams) -> FactResult:
    sid, name = "P9", "mindfulness_dose_anchor_lies_inside_published_ci"
    tier, src = "CALIB", PUB_MINDFUL_SRC
    try:
        g = pp.drs()["mindfulness_gain"].e(pp.t_mind_min)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    inside = PUB_MINDFUL_LO <= g <= PUB_MINDFUL_HI
    s = (f"e(t_mind_min={pp.t_mind_min}) = {g:.5f} ; published g={PUB_MINDFUL_G} "
         f"[{PUB_MINDFUL_LO}, {PUB_MINDFUL_HI}] ; inside={inside}")
    if inside:
        return _ok(sid, name, src, tier, f"{g:.5f}",
                   f"{PUB_MINDFUL_G} [{PUB_MINDFUL_LO}, {PUB_MINDFUL_HI}]",
                   "落在 CI 内（区间判据）",
                   s + "  ⭐ 参考剂量 30 min 落在 d_sat 上 => 该点**恰好等于 e_max**，"
                       "而 e_max 就是发表值本身 => 本条实质断言『参考剂量取在饱和处』。"
                       "⚠ 该发表效应量的**结局是情绪调节**，不是运动表现 => 见 P13 的"
                       "外推标记（两条一起看才完整）。")
    return _bad(sid, name, src, tier, f"{g:.5f}",
                f"{PUB_MINDFUL_G} [{PUB_MINDFUL_LO}, {PUB_MINDFUL_HI}]",
                "落在 CI 内（区间判据）", s + "  => 参考剂量下的增益掉出发表 CI。")


# ======================================================================
# P10 -- 焦虑：由**同一行**的 CI 半宽与 tau^2 复算发表 PI        REPRO
# ======================================================================
def p10_anxiety_pi_reconstructs_from_ci_and_tau2(pp: R.PsyParams) -> FactResult:
    sid, name = "P10", "anxiety_prediction_interval_recomputed_from_ci_and_tau2"
    tier, src = "REPRO", PUB_CSAI2_SRC
    try:
        pred_ca = R.re_pi_halfwidth(pp.anx_ci_half_pub, pp.anx_tau2_pub)
        pred_sa = R.re_pi_halfwidth(pp.anx_sa_ci_half_pub, pp.anx_sa_tau2_pub)
        model_pi = R.anxiety_pi_width(pp)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    gap_ca = abs(pred_ca - PUB_CA_PI_HALF)
    gap_sa = abs(pred_sa - PUB_SA_PI_HALF)
    # ① 两条 PI 都由 (CI_half, tau^2) 复算，无自由参数
    fit = gap_ca <= PUB_PI_TOL and gap_sa <= PUB_PI_TOL
    # ② 「PI 跨零 而 CI 不跨零」—— 同一张表的两列，双向可判
    ci_excl = PP_CA_CI_EXCL = (pp.anx_ci_half_pub < abs(PUB_CA_G))
    pi_incl = pred_ca > abs(PUB_CA_G)
    sa_ci_excl = pp.anx_sa_ci_half_pub < abs(PUB_SA_G)
    sa_pi_incl = pred_sa > abs(PUB_SA_G)
    contrast = ci_excl and pi_incl and sa_ci_excl and sa_pi_incl
    # ③ 模型自己的个体层 PI 必须**不窄于**发表的 PI（保守性）
    conservative = model_pi >= PUB_CA_PI_HALF - 1e-12
    ok = fit and contrast and conservative
    s = (f"CA: predict 1.96*sqrt(tau2+SE^2)={pred_ca:.5f} vs published {PUB_CA_PI_HALF} "
         f"(gap={gap_ca:.4f}) ; SA: {pred_sa:.5f} vs {PUB_SA_PI_HALF} (gap={gap_sa:.4f}) ; "
         f"CI 排除零/ PI 包含零: CA {ci_excl}/{pi_incl} SA {sa_ci_excl}/{sa_pi_incl} ; "
         f"模型个体层 PI 半宽={model_pi:.5f} >= {PUB_CA_PI_HALF}")
    if ok:
        return _ok(sid, name, src, tier,
                   f"CA {pred_ca:.4f} / SA {pred_sa:.4f}",
                   f"CA {PUB_CA_PI_HALF} / SA {PUB_SA_PI_HALF}", f"+/-{PUB_PI_TOL}",
                   s + "  ⭐ 这一条把该 meta 摘要里那句『Prediction intervals were wide for "
                       "all primary analyses』**落成一个可算、可核的数**：PI 半宽由同一行的 "
                       "CI 半宽与 Tau^2 复算（PI = z*sqrt(tau2 + (CI_half/z)^2)），"
                       "**没有自由参数**；且复算出的 PI 必须**跨零**而同一行的 CI **不跨零** ——"
                       "这正是正文那句『95% CIs excluded zero ... while the 95% prediction "
                       "intervals ...』。喂靶动 CI 半宽或 tau^2 => 复算值偏离发表值 => 变红。")
    return _bad(sid, name, src, tier, f"CA {pred_ca:.4f} / SA {pred_sa:.4f}",
                f"CA {PUB_CA_PI_HALF} / SA {PUB_SA_PI_HALF}", f"+/-{PUB_PI_TOL}",
                s + "  => 复算的 PI 与发表值不符，或跨零结构不成立。")


# ======================================================================
# P11 -- 焦虑是 IZOF（斜率符号在个体间**翻转**）        CONFORM
# ======================================================================
def p11_anxiety_izof_slopes_flip(pp: R.PsyParams) -> FactResult:
    sid, name = "P11", "izof_slope_sign_flips_across_individuals_and_reference_is_over_aroused"
    tier, src = "CONFORM", (PUB_CSAI2_SRC + " ; 倒 U/IZOF 的口径见正文'individual zones of "
                            "optimal functioning'（摘要逐字）"
                            " ; ⚠ 第三条腿（参考场景相对最优区的位置）是**本模型参考场景**"
                            "的断言，⛔ 不是文献值")
    try:
        anx = pp.izof_opt + 8.0            # 参考个体 A 的**焦虑值**：落在其最优之上
        opt_a, opt_b = pp.izof_opt, pp.izof_opt + 16.0
        s_a = R.anx_perf_slope(anx, pp, opt=opt_a)
        s_b = R.anx_perf_slope(anx, pp, opt=opt_b)
        lin = R.dataclasses.replace(pp, anx_model="linear")
        l_a = R.anx_perf_slope(anx, lin, opt=opt_a)
        l_b = R.anx_perf_slope(anx, lin, opt=opt_b)
        analytic = -2.0 * (anx - opt_a) / (pp.izof_width ** 2)
        # 参考场景的赛前唤醒（= anxiety_series 的初值；有/无动力学两种情形下都等于 anx0）
        anx_ref = R.anxiety_series(pp)[0]
        over_aroused = pp.izof_opt < anx_ref
        outside_zone = R.izof_perf(anx_ref, pp.izof_opt, pp.izof_width) <= 0.0
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    flip = s_a * s_b < 0.0
    lin_no_flip = not (l_a * l_b < 0.0)
    exact = abs(s_a - analytic) <= 1e-15
    ok = flip and lin_no_flip and exact and over_aroused and outside_zone
    s = (f"@anx={anx}: slope(opt={opt_a})={s_a:+.5f} slope(opt={opt_b})={s_b:+.5f} "
         f"product={s_a * s_b:+.5f} => flip={flip} ; linear 模型 product={l_a * l_b:+.5f} "
         f"=> 不翻={lin_no_flip} ; 解析值 -2(anx-opt)/w^2={analytic:+.5f} "
         f"（w={pp.izof_width}） ; 参考场景: opt={pp.izof_opt} < 赛前唤醒={anx_ref} "
         f"=> over_aroused={over_aroused} ; izof_perf(唤醒={anx_ref})="
         f"{R.izof_perf(anx_ref, pp.izof_opt, pp.izof_width):+.4f} <= 0 => "
         f"outside_zone={outside_zone}")
    if ok:
        return _ok(sid, name, src, tier, f"{s_a:+.4f} / {s_b:+.4f}",
                   "IZOF：同一焦虑下不同个体符号相反 · 参考场景在最优区之外（含边界）",
                   "符号积 < 0 + 解析式 1e-15 + 参考场景位置",
                   s + "  ⭐ 判据的**形状**就是它的内容：『全局单调』被排除不是修辞，"
                       "而是断言的一**条**（linear 模型下乘积恒正 => 同一条 fact 会红）。"
                       "⚠ 不用『水平』判符号：倒 U 相对自己的峰永远 <= 0 => 那是恒同号的"
                       "**退化**判据。⭐ 第三、四条腿给 `izof_opt`/`izof_width` 两条**活的**"
                       "喂靶入口：参考个体（opt=12）必须**低于**参考赛前唤醒（25，"
                       "anx0）——即参考场景是一个**过度唤醒**的人；且该唤醒必须落在"
                       "个体最优区**之外（含边界）**。这两条一起把『参考场景是什么样的人』"
                       "写成可证伪的句子，⛔ 不是留给读者的印象。")
    return _bad(sid, name, src, tier, s,
                "IZOF：同一焦虑下不同个体符号相反 · 参考场景在最优区之外（含边界）",
                "符号积 < 0 + 解析式 1e-15 + 参考场景位置",
                s + "  => IZOF 结构被换成全局单调/被抹平，或参考场景落在最优区之内。")


# ======================================================================
# P12 -- 同一个依从率在两条通道上的**不同形状**        CONFORM
# ======================================================================
def p12_adherence_shape_differs_across_channels(pp: R.PsyParams) -> FactResult:
    sid, name = "P12", "adherence_is_exact_scaling_on_ctl_but_not_on_damage"
    tier, src = "CONFORM", (PUB_A3 + " ：`impulse_response` 对 w **线性**；"
                            "`damage_series` 带容量上限与恢复项 => 非线性")
    try:
        loads = M.synthetic_history()
        a = pp.adherence_a
        base = R.op_adherence(loads, 1.0)
        scaled = R.op_adherence(loads, a)
        lin_ctl = all(abs(scaled.ctl[i] - a * base.ctl[i]) <= 1e-12
                      for i in range(len(base.ctl)))
        lin_atl = all(abs(scaled.atl[i] - a * base.atl[i]) <= 1e-12
                      for i in range(len(base.atl)))
        d_base = M.damage_series(loads, k=pp.base.dmg_k, cap=pp.base.dmg_capacity,
                                 p=pp.base.dmg_exponent,
                                 recovery=pp.base.dmg_recovery)[-1].damage
        d_scaled = M.damage_series([a * w for w in loads], k=pp.base.dmg_k,
                                   cap=pp.base.dmg_capacity, p=pp.base.dmg_exponent,
                                   recovery=pp.base.dmg_recovery)[-1].damage
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    live = d_base > 0.0 and d_scaled > 0.0
    rel_gap = abs(d_scaled - a * d_base) / max(abs(a * d_base), 1e-30)
    nonlinear = live and rel_gap >= 0.50
    ok = lin_ctl and lin_atl and nonlinear
    s = (f"CTL/ATL 逐点等于 a*基线: {lin_ctl}/{lin_atl} ; 损伤通道: "
         f"damage({a}*load)={d_scaled:.8f} vs {a}*damage(load)={a * d_base:.8f} "
         f"=> 相对偏差={rel_gap:.4f} (要求 >= 0.50)")
    if ok:
        return _ok(sid, name, src, tier, f"rel_gap={rel_gap:.4f}", "CTL 精确线性 + 损伤非线性",
                   "1e-12（线性侧）/ >= 0.50（非线性侧）",
                   s + "  ⭐ 一个旋钮（`adherence_a`）在两个通道上**形状不同**："
                       "急性:慢性通道是**一次齐次**的（a 只是缩放），而损伤累积通道"
                       "带容量上限与恢复项 => 把负荷整体乘 0.75 **不等于**把损伤乘 0.75。"
                       "⚠ 这条限制正是 A5R 那类『把依从当成一个系数』写法的盲区："
                       "低依从会**改变**训练的结构（哪些天才累积损伤），不是等比缩小。")
    return _bad(sid, name, src, tier, f"rel_gap={rel_gap:.4f}",
                "CTL 精确线性 + 损伤非线性", "1e-12（线性侧）/ >= 0.50（非线性侧）",
                s + "  => 两通道形状被抹平（或损伤通道退化到 0）。")


# ======================================================================
# P13 -- 出处分离是**结构性**的（LIT 的饱和必须指名出处；外推必须自报）  CONFORM
# ======================================================================
def p13_provenance_separation_is_structural(pp: R.PsyParams) -> FactResult:
    sid, name = "P13", "lit_saturations_name_a_source_and_extrapolation_is_declared"
    tier, src = "CONFORM", (PUB_A2_CTL + " 的同族判据（把『模型预测 vs 文献值必须分开标』"
                            "落成**字段级**断言，从而可被喂靶）")
    try:
        drs = pp.drs()
        bad_tags = {k: (dr.sat_prov, dr.thr_prov) for k, dr in drs.items()
                    if dr.sat_prov not in ("LIT", "PRED")
                    or dr.thr_prov not in ("LIT", "PRED")}
        lit = {k: dr for k, dr in drs.items() if dr.sat_prov == "LIT"}
        unnamed = [k for k, dr in lit.items()
                   if not dr.sat_src.strip() or ("doi:" not in dr.sat_src
                                                 and "doi " not in dr.sat_src)]
        n_lit = len(lit)
        n_pred = sum(1 for dr in drs.values() if dr.sat_prov == "PRED")
        mf = drs["mindfulness_gain"]
        declares = ("EXTRAPOLATED" in mf.sat_src
                    and "emotion regulation" in mf.sat_src)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = (not bad_tags) and (not unnamed) and n_lit >= 1 and n_pred >= 1 and declares
    s = (f"非法标签={bad_tags} ; LIT 饱和未指名出处={unnamed} ; LIT={n_lit} PRED={n_pred} ; "
         f"正念条目自报外推={declares}")
    if ok:
        return _ok(sid, name, src, tier,
                   f"{len(drs)} 条全部带 LIT/PRED；LIT={n_lit} 条皆指名",
                   "LIT 与 PRED 各自 >= 1；LIT 必须指名出处；外推必须自报",
                   "字段级（可喂靶）",
                   s + "  ⭐ 两条通路在**数据结构上**分开：`sat_prov=LIT` 的必须给出可追溯"
                       "出处（含 doi），`sat_prov=PRED` 的必须承认没有文献值。"
                       "第三腿针对**外推**：正念那条的唯一一手效应量测的是"
                       "**emotion regulation**，把它接到 PERF 是一次外推 => "
                       "该字段必须逐字含 EXTRAPOLATED 与 emotion regulation。"
                       "喂靶把 sat_src 抹成空串、或把 sat_prov 改成非法值 => 变红。")
    return _bad(sid, name, src, tier, s,
                "LIT 与 PRED 各自 >= 1；LIT 必须指名出处；外推必须自报",
                "字段级（可喂靶）", s + "  => 出处分离被破坏。")


# ======================================================================
# P14 -- 中间目标奖励**移动**最优策略（Ng 1999 的非势函数侧）        PRED
# ======================================================================
def p14_checkpoint_reward_moves_policy(pp: R.PsyParams) -> FactResult:
    sid, name = "P14", "non_potential_checkpoint_reward_moves_the_optimal_policy"
    tier, src = "PRED", (PUB_NG1999 + "（定理：**势函数**塑形下最优策略逐位不变；"
                         "⇒ 非势函数的中间目标奖励**必然移动**它。" + PUB_A4_L5 + "）")
    try:
        off = R.dataclasses.replace(pp, mdp_bonus_c=0.0)
        pi_off = R.policy_of(R.backward_induction(off))
        pi_on = R.policy_of(R.backward_induction(pp))
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    moved = [s for s in pi_off if pi_on.get(s, -1) != pi_off[s]]
    slower = sum(1 for s in moved if pi_on[s] < pi_off[s])
    faster = sum(1 for s in moved if pi_on[s] > pi_off[s])
    top = max(pp.mdp_checkpoints) if pp.mdp_checkpoints else 0
    outside = sum(1 for s in moved if s[0] > top - 1)
    ok = (len(moved) > 0) and slower == 0 and outside == 0
    s = (f"moved={len(moved)}/{len(pi_off)} states ; faster={faster} slower={slower} ; "
         f"checkpoints={pp.mdp_checkpoints} c={pp.mdp_bonus_c} slack={pp.mdp_slack} ; "
         f"越出 {{i <= max(k)-1 = {top - 1}}} 的={outside}")
    if ok:
        return _ok(sid, name, src, tier, f"moved={len(moved)} (slower=0)",
                   "定理：非势函数塑形**移动**最优策略；势函数塑形不动",
                   "严格 > 0 且方向不慢 + 局部性上界",
                   s + "  ⭐ 同一条定理的两侧都被本包测过：势函数侧由 LAW L10/L10b/L10c "
                       "数值复核（逐位不变，两个无关 Phi + Phi+const），非势函数侧就是本条"
                       "（**移动**，且方向不慢）。喂靶：把 c 归零、把检查点表清空、把 slack "
                       "放大到恒达标、或把能量/段数压到兑现不了 => 移动消失 => 变红。")
    return _bad(sid, name, src, tier, s,
                "定理：非势函数塑形**移动**最优策略；势函数塑形不动",
                "严格 > 0 且方向不慢 + 局部性上界",
                s + "  => 中间目标奖励没有移动策略（或方向/局部性被破坏）。")


# ======================================================================
# P15 -- 本模型**没有**焦虑动力学        LIMIT
# ======================================================================
def p15_anxiety_has_no_dynamics(pp: R.PsyParams) -> FactResult:
    sid, name = "P15", "anxiety_is_a_static_scalar_with_no_time_evolution"
    tier = "LIMIT"
    src = (PUB_CSAI2_SRC + "  ；本模型把赛前焦虑当**静态输入** —— 这是一条被写下来的限制")
    retires = ("把 `anx_dyn_tau` 设成 > 0（给出指数弛豫）时，序列不再恒定 => 本条变红，"
               "此时应把它改写成关于弛豫时间常数的 REPRO/PRED 断言。")
    try:
        ser = R.anxiety_series(pp)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    flat = max(ser) - min(ser) <= 1e-15
    s = (f"anx_dyn_tau={pp.anx_dyn_tau} ; series[min,max]=[{min(ser)}, {max(ser)}] "
         f"n={len(ser)} ; flat={flat}")
    if flat:
        return _ok(sid, name, src, tier, f"幅度={max(ser) - min(ser):.3e}", "0（无动力学）",
                   "1e-15",
                   s + "  ⚠ 这是**限制**不是发现：模型里焦虑没有状态变量，"
                       "赛前焦虑的**时间过程**（唤醒如何在赛前 24 h 内演化）不可表达；"
                       "该 meta 摘要逐字要求『prioritize measurement ... the day of "
                       "performance with longitudinal, idiographic assessments』=>"
                       " 恰恰是**纵向**那一半本模型表达不了。", retires)
    return _bad(sid, name, src, tier, s, "0（无动力学）", "1e-15",
                s + "  => 焦虑已具备时间演化（按 self_retires_when 改写本条）。", retires)


# ======================================================================
# P16 -- 依从 × 技能**可分离**（无交互项）+ 参考场景的强度上限是恒等        LIMIT
# ======================================================================
def p16_adherence_and_skill_are_separable(pp: R.PsyParams) -> FactResult:
    sid, name = "P16", "adherence_and_skill_are_separable_and_reference_ceiling_is_identity"
    tier, src = "LIMIT", (PUB_A2_CTL + " ；`adherence_a` 与 `n_psy_ses` 是两个独立控制量"
                          "（D10 的 `CTL`）—— 本条断言本模型**没有**它们的交互项")
    retires = ("把 `adh_skill_coupling` 设成非零（补上交互项）时，两个技能集下的比值不再"
               "相等 => 本条变红，此时应改写成 REPRO/PRED 的交互项断言。")
    try:
        hi = R.dataclasses.replace(pp, adherence_a=0.90)
        r_all = R.perf_index(hi) / R.perf_index(pp)
        r_one = R.perf_index(hi, ["imagery"]) / R.perf_index(pp, ["imagery"])
        sep = abs(r_all - r_one) <= 1e-15
        live_hi = R.perf_index(R.dataclasses.replace(pp, n_psy_ses=8.0))
        live_lo = R.perf_index(R.dataclasses.replace(pp, n_psy_ses=1.0))
        live = live_hi > live_lo
        loads = M.synthetic_history()
        free = R.sustainable_load_trace(loads, pp)
        base = R.op_adherence(loads, 1.0)
        identity = (len(free.ctl) == len(base.ctl)
                    and all(abs(free.ctl[i] - base.ctl[i]) <= 1e-12
                            for i in range(len(base.ctl)))
                    and all(abs(free.atl[i] - base.atl[i]) <= 1e-12
                            for i in range(len(base.atl))))
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = sep and live and identity
    s = (f"perf(a=0.90)/perf(a=0.75): 全技能={r_all:.10f} 单技能={r_one:.10f} "
         f"=> 可分离={sep} ; 技能通道仍活着（n=8 > n=1）={live} ; "
         f"ceiling_load={pp.ceiling_load} 时 Omega_S 逐位恒等={identity}")
    if ok:
        return _ok(sid, name, src, tier, f"|dratio|={abs(r_all - r_one):.3e}",
                   "0（无交互项）+ 技能通道非退化 + 参考上限恒等", "1e-15 / 1e-12",
                   s + "  ⚠ 这是**限制**：`adherence_a` 与技能在参考场景下**正交**，"
                       "而两个技能集下的比值相等**同时**由『技能通道确实活着』钉住 ——"
                       "否则『可分离』会被一个**什么都不影响**的退化模型自动满足（"
                       "比值恒等于 1 的平凡解）。喂靶：给耦合项、把技能剂量压到阈值下、"
                       "把强度上限压到咬住 => 三条腿各有一条会红。", retires)
    return _bad(sid, name, src, tier, s,
                "0（无交互项）+ 技能通道非退化 + 参考上限恒等", "1e-15 / 1e-12",
                s + "  => 可分性/非退化/参考上限恒等被破坏（按 self_retires_when 处理）。",
                retires)


# ======================================================================
# P17 -- 自我效能把可承受强度**抬高**一个可算的幅度        CONFORM
# ======================================================================
def p17_self_efficacy_channel_live_saturating_bounded(pp: R.PsyParams) -> FactResult:
    sid, name = "P17", "self_efficacy_channel_is_live_saturating_and_bounded"
    tier, src = "CONFORM", (PUB_BEIJING2026_SRC +
                            " ；带 [1.0, 1.20] 的上界是 PRED（该文**无效应量**）")
    try:
        dr = pp.drs()["se_ceiling"]
        p0 = R.perf_index(R.dataclasses.replace(pp, eff_phi=0.0))
        p_ref = R.perf_index(pp)                       # 参考场景（默认 eff_phi=0.20）
        p_big = R.perf_index(R.dataclasses.replace(pp, eff_phi=5.0))
        ratio = p_ref / p0
        live = p_ref > p0
        saturates = abs(p_big - p_ref) <= 1e-12 * max(abs(p_ref), 1.0)
        bounded = 1.0 < ratio <= 1.20
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = live and saturates and bounded
    s = (f"eff_phi={pp.eff_phi} (d_min={dr.d_min} d_sat={dr.d_sat} e_max={dr.e_max}) ; "
         f"perf(phi=0)={p0:.8f} perf(ref)={p_ref:.8f} perf(phi=5)={p_big:.8f} ; "
         f"ratio={ratio:.8f} ; live={live} saturates={saturates} bounded={bounded}")
    if ok:
        return _ok(sid, name, src, tier, f"ratio={ratio:.6f}",
                   "live(>1) · saturates · ratio <= 1.20", "带判据 + 饱和 1e-12",
                   s + "  ⭐ 三条腿互相**不蕴含**（守的是三个不同的失败模式）："
                       "① `live`：效能通道确实动（否则『抬高』是空话）；"
                       "② `saturates`：剂量超过 d_sat 之后**不再**增益 —— 这是一条**真的**"
                       "结构断言，任何『线性无饱和』的实现都会红；"
                       "③ `bounded`：增益上限 20%（防效能压倒一切）。"
                       "⚠ 本文件第一版把这一条写成 `perf(phi)/perf(0) == 1+e(phi)` ——"
                       "那是**恒真**的（两边由同一个唯一依赖 phi 的因子算出），"
                       "已按准则 06 换成本形状。")
    return _bad(sid, name, src, tier, f"ratio={ratio:.6f}",
                "live(>1) · saturates · ratio <= 1.20", "带判据 + 饱和 1e-12",
                s + "  => 效能通道死了/没有饱和/越过增益上界。")


# ======================================================================
# P18 -- 目标**类型**（过程/结果）在本模型里是惰性的        LIMIT
# ======================================================================
def p18_goal_type_alone_is_inert(pp: R.PsyParams) -> FactResult:
    sid, name = "P18", "goal_type_process_vs_outcome_alone_carries_no_gain"
    tier, src = "LIMIT", (PUB_MCCORMICK_SRC + " ; " + PUB_IRSEP2021_SRC)
    retires = ("把 `goal_type_gain` 的参考值改成非零（即：让目标**类型**本身带增益）时，"
               "不变性那条腿变红 => 此时应改写成关于过程/结果目标差的 REPRO/PRED 断言。")
    try:
        inert = abs(R.perf_index(pp)
                    - R.perf_index(R.dataclasses.replace(pp, goal_type_gain=0.0))) <= 1e-15
        g_goal = R.skill_gain("goalset", pp)
        dose_live = g_goal > 0.0
        gf = R.PsyParams.__dataclass_fields__
        only = sorted(k for k in gf if "goal_type" in k)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = inert and dose_live and only == ["goal_type_gain"]
    s = (f"perf 对 goal_type_gain(参考值={pp.goal_type_gain}) 不变={inert} ; "
         f"目标设定的**剂量**通道活着（skill_gain('goalset')={g_goal:.5f}）={dose_live} ; "
         f"名字含 'goal_type' 的字段={only}")
    if ok:
        return _ok(sid, name, src, tier, f"inert=True, goalset={g_goal:.5f}",
                   "类型惰性 · 剂量通道非零", "1e-15",
                   s + "  ⚠ 这是**限制**：D10 要求覆盖『过程目标 vs 结果目标』，"
                       "而本模型对**类型**没有表示 —— 唯一活的通道是目标设定的"
                       "**课次剂量**（goalset_gain 的剂量轴）。"
                       "IRSEP 2021 逐字把 goal characteristics 上的证据写成 'mixed' =>"
                       " 这就是**不**给类型建通道的理由，但『不给』必须被写成一条可证伪的"
                       "限制（本条），而不是被静默省略。", retires)
    return _bad(sid, name, src, tier, s, "类型惰性 · 剂量通道非零", "1e-15",
                s + "  => 类型不再惰性/剂量通道死掉（按 self_retires_when 处理）。", retires)


# ======================================================================
# P19 -- RPE 上限**截断训练日**（且截断随上限严格单调）        PRED
# ======================================================================
def p19_rpe_cap_truncates_days_monotonically(pp: R.PsyParams) -> FactResult:
    sid, name = "P19", "rpe_cap_truncates_whole_training_days_monotonically"
    tier, src = "PRED", ("Borg 6-20 口径的黄刻度线性重标定 `RPE = rpe_int + rpe_slope*w`"
                         "（本模型的可测预测：上限越低，被**整日清零**的越多）")
    try:
        loads = M.synthetic_history()
        tr = R.op_truncate(loads, pp.rpe_cap, pp)
        n_ref = sum(1 for w in tr.load_out if abs(w) <= 1e-15)
        # 两侧参考：上限 = RPE(最大负荷) => 不咬（0 天）；上限 = 截距 => 全咬（全部天）
        cap_free = R.rpe_of(max(loads), pp)
        cap_all = pp.rpe_int
        n_free = sum(1 for w in R.op_truncate(loads, cap_free, pp).load_out
                     if abs(w) <= 1e-15)
        n_all = sum(1 for w in R.op_truncate(loads, cap_all, pp).load_out
                    if abs(w) <= 1e-15)
        n_days = len(loads)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    ok = (n_free == 0) and (n_ref >= 1) and (n_ref < n_all) and (n_all >= n_ref)
    s = (f"rpe_int={pp.rpe_int} slope={pp.rpe_slope} cap={pp.rpe_cap} ; "
         f"清零天数: 上限=RPE(max load)={cap_free:.3f} -> {n_free} ; "
         f"参考上限 {pp.rpe_cap} -> {n_ref} ; 上限=截距 {cap_all} -> {n_all} / {n_days} 天")
    if ok:
        return _ok(sid, name, src, tier, f"{n_ref}/{n_days} 天被清零",
                   "严格单调：0 < n(cap) < n(rpe_int)", "两侧严格不等号",
                   s + "  ⭐ 判据是**三点的严格单调**，两侧都被夹住：上限抬到最大负荷之上"
                       "必须**一天都不清零**，上限压到截距必须**清掉全部**（否则『有上限』"
                       "这句话可以被一个恒不咬或恒全咬的实现自动满足 —— 那样它对**放松**"
                       "方向失明）。喂靶：cap 设到两侧端点、slope 归零、截距抬到上限之上"
                       " => 各有一条腿会红。")
    return _bad(sid, name, src, tier, f"n_ref={n_ref} n_free={n_free} n_all={n_all}",
                "严格单调：0 < n(cap) < n(rpe_int)", "两侧严格不等号",
                s + "  => 截断不随上限单调，或两侧参考臂失效。")


# ======================================================================
FACTS = [
    p1_imagery_anchor_in_published_ci,
    p2_max_rule_under_predicts_broader_class,
    p3_rpe_mediation_sole_route,
    p4_three_skills_positive_distinct_subadditive,
    p5_mental_fatigue_negative_and_threshold,
    p6_verbenc_and_headtohead_positive_distinct,
    p7_competition_cue_ratio_band,
    p8_sport_type_pain_directions,
    p9_mindfulness_anchor_in_published_ci,
    p10_anxiety_pi_reconstructs_from_ci_and_tau2,
    p11_anxiety_izof_slopes_flip,
    p12_adherence_shape_differs_across_channels,
    p13_provenance_separation_is_structural,
    p14_checkpoint_reward_moves_policy,
    p15_anxiety_has_no_dynamics,
    p16_adherence_and_skill_are_separable,
    p17_self_efficacy_channel_live_saturating_bounded,
    p18_goal_type_alone_is_inert,
    p19_rpe_cap_truncates_days_monotonically,
]

FACT_ID = {fn(R.PsyParams()).id: fn for fn in FACTS}


# ======================================================================
# 喂靶：每条 fact 的**具名坏输入**
#   只许扰动**模型输入**，不许扰动**期望值**（PUB_* 常数是期望，改了就是假红）。
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict]] = {
    "P1":  [{"n_psy_ses": 1.0},                          # 剂量落到阈值之下 => 效应恰好 0
            {"drs_override": {"imagery_gain": {"e_max": 0.10}}}],
    "P2":  [{"multi_skill_rule": "sum"},                 # 可加 => 合成值越过带/中点
            {"drs_override": {"goalset_gain": {"e_max": 0.95}}}],
    "P3":  [{"rpe_channel_open": False, "rpe_bypass_gain": 0.05},   # 旁路泄漏
            {"n_psy_ses": 1.0}],                         # 开着也不产生效应
    "P4":  [{"multi_skill_rule": "sum"},
            {"drs_override": {"imagery_gain": {"e_max": 0.30}}}],   # 0.30*5/7 == 自我对话
    "P5":  [{"drs_override": {"mentalfatigue_loss": {"polarity": 1}}},
            {"mf_pre_min": 0.0}],
    "P6":  [{"drs_override": {"verbenc_gain": {"e_max": 0.15}}},    # 与头对头相等
            {"drs_override": {"verbenc_gain": {"d_min": 1.0, "d_sat": 2.0}}}],  # 剂量 1 处为 0
    "P7":  [{"drs_override": {"headtohead_gain": {"e_max": 0.05}}},
            {"drs_override": {"verbenc_gain": {"e_max": 0.50}}}],
    "P8":  [{"pain_mod": {"strength": {"HPT": 0.90}}},
            {"pain_mod": {"endurance": {"HPTol": 0.95}}},
            {"pain_mod": {"endurance": {"CPM": 0.80}}},
            {"pain_mod": {"control": {"pain": 0.70}}}],
    "P9":  [{"t_mind_min": 10.0},                        # 落在阈值上 => 效应 0
            {"t_mind_min": 20.0}],
    "P10": [{"anx_ci_half_pub": 0.90}, {"anx_tau2_pub": 0.0},
            {"anx_sa_ci_half_pub": 0.90}, {"anx_sa_tau2_pub": 0.0},
            {"tau2_ind": 0.0, "sig2_within": 0.0}],      # 模型自己的 PI 塌到 0
    "P11": [{"anx_model": "linear"},                     # 全局单调 => 符号不翻
            {"izof_opt": 60.0},                          # 最优高过赛前唤醒 => 参考场景不再过度唤醒
            {"izof_width": 20.0}],                       # 最优区宽到把参考唤醒包进去
    "P12": [{"adherence_a": 1.0},                        # 损伤非线性腿退化
            {"dmg_capacity": 1e9},                       # 损伤恒 0 => 两臂退化为 0==0
            {"dmg_k": 0.0}],
    "P13": [{"drs_override": {"mindfulness_gain": {"sat_src": "n/a"}}},
            {"drs_override": {"imagery_gain": {"sat_prov": "GUESS"}}},
            {"drs_override": {"imagery_gain": {"sat_src": ""}}}],
    "P14": [{"mdp_bonus_c": 0.0},                        # 两臂重合
            {"mdp_checkpoints": ()},                     # 没有检查点
            {"mdp_slack": 1e9},                          # 恒达标 => 奖励变成常数
            {"mdp_n_seg": 2},                            # 时域短到兑现不了
            {"mdp_energy": 6}],                          # 能量不足以到检查点
    "P15": [{"anx_dyn_tau": 5.0},
            {"anx_dyn_tau": 0.5}],
    "P16": [{"adh_skill_coupling": 0.5},                 # 补上交互项
            {"ceiling_load": 40.0}],                     # 强度上限咬住 => 不再恒等
    "P17": [{"eff_phi": 0.0},                            # 通道死 => ratio == 1
            {"drs_override": {"se_ceiling": {"e_max": 0.50}}},   # 越过增益上界
            {"drs_override": {"se_ceiling": {"d_sat": 100.0}}}],  # 无饱和 => p(5) != p(ref)
    "P18": [{"goal_type_gain": 0.05},                    # 类型带增益 => 不变性破
            {"n_psy_ses": 1.0},                          # 剂量通道死
            {"drs_override": {"goalset_gain": {"d_min": 7.0, "d_sat": 8.0}}}],
    "P19": [{"rpe_cap": 6.0},                            # 压到截距 => 全部清零
            {"rpe_cap": 40.0},                           # 抬到最大负荷之上 => 一天不清
            {"rpe_slope": 0.0},                          # 斜率归零 => 恒不咬
            {"rpe_int": 30.0}],                          # 截距高于上限 => 恒全咬
}

SELFTEST_MUST_FAIL = set(BAD_INPUTS)

# ⭐ 条数**下界**：`FACTS_FLOOR = 19`（= 本包实测条数）。
#   ⛔ 不加下界的计数闸塌到 1 也全绿 —— 而 `19/19 PASS` 里的 19 是 `len(FACTS)`
#   （**相对量**）：某条 fact 若被**条件性静默移除**（从 `FACTS` 里拿掉而不抛异常），
#   就会打成 `18/18 PASS` **仍然全绿**。⇒ 条数本身必须是一条**会红的断言**。
#   形状照范本 `ext/recovery/facts_recovery.py:624` 与 `ext/medicine/run_medicine.py:50`。
#   ⚠ 2026-10-16 补：初版漏了这条下界，而**范本里有** —— 是核对 race-tactics 时
#     回头发现的（准则 23：一条判据该用在哪几处，要枚举，⛔ 不是写完一处就算）。
#   ⚠ 边界：构造失败会**抛** ⇒ 走 rc=2（"没跑"），本下界**只**覆盖「条件性静默移除」这一种。
FACTS_FLOOR = 19


def apply_override(base: R.PsyParams, override: Dict) -> R.PsyParams:
    """只改**模型输入**：`M.Params` 的字段与 `PsyParams` 自己的字段；不动期望常数。

    未知键**抛异常**（不静默忽略 —— 一个被忽略的喂靶键会让该 fact 假绿）。
    """
    bd = {f: getattr(base.base, f) for f in base.base.__dataclass_fields__}
    rd = {f: getattr(base, f) for f in base.__dataclass_fields__ if f != "base"}
    for k, v in override.items():
        if k in bd:
            bd[k] = v
        elif k in rd:
            rd[k] = v
        else:
            raise KeyError(f"apply_override: {k!r} 既不是 M.Params 也不是 PsyParams 的字段"
                           f" —— 喂靶键不许被静默忽略")
    return R.PsyParams(base=M.Params(**bd), **rd)


# ======================================================================
# NOOP_INPUTS —— 每条事实的**无关扰动**（应当**保持绿**）
# ----------------------------------------------------------------------
# 为什么必须**非平凡**：若 no-op 写成 `{}`（空覆盖），它对该事实**恒等**
#   => 「保持绿」是**恒真**的，什么都没证到。
#   => 本表每一条都**必须真的动过某个量**：见 `control_audit` 的 `perturbation_real`
#     —— 它拿这条扰动去跑**全部**事实，要求**至少一条别的**事实的 `sim` 变了。
#       「无关」= 对**本事实**无关，不是对**模型**无关。
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "P1":  [{"t_mind_min": 20.0}],                       # 正念剂量 vs 意象锚
    "P2":  [{"t_mind_min": 20.0}],                       # 正念剂量 vs 多技能合成
    "P3":  [{"t_mind_min": 20.0}],                       # 正念剂量 vs RPE 通路
    "P4":  [{"t_mind_min": 20.0}],                       # 正念剂量 vs 三技能结构
    "P5":  [{"t_mind_min": 20.0}],                       # 正念剂量 vs 心理疲劳方向
    "P6":  [{"mf_pre_min": 0.0}],                        # 心理疲劳 vs 鼓励/头对头
    "P7":  [{"t_mind_min": 20.0}],                       # 正念剂量 vs 头对头/鼓励比值
    "P8":  [{"n_psy_ses": 8.0}],                         # 技能剂量 vs 疼痛画像
    "P9":  [{"n_psy_ses": 1.0}],                         # 技能剂量 vs 正念锚
    "P10": [{"mf_pre_min": 0.0}],                        # 心理疲劳 vs 焦虑 PI 复算
    "P11": [{"t_mind_min": 20.0}],                       # 正念剂量 vs IZOF 斜率
    "P12": [{"n_psy_ses": 8.0}],                         # 技能剂量 vs 依从形状
    "P13": [{"mf_pre_min": 0.0}],                        # 心理疲劳 vs 出处分离
    "P14": [{"t_mind_min": 20.0}],                       # 正念剂量 vs MDP 策略
    "P15": [{"n_psy_ses": 8.0}],                         # 技能剂量 vs 焦虑动力学
    "P16": [{"mf_pre_min": 0.0}],                        # 心理疲劳 vs 可分离性
    "P17": [{"t_mind_min": 20.0}],                       # 正念剂量 vs 效能上限
    "P18": [{"mf_pre_min": 0.0}],                        # 心理疲劳 vs 目标类型惰性
    "P19": [{"n_psy_ses": 8.0}],                         # 技能剂量 vs RPE 截断
}

RED_STATUSES = ("FAIL", "ERROR", "SKIP")      # 与 run_psychology.RED 同一把尺子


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


def _run_all(pp: R.PsyParams) -> Dict[str, FactResult]:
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


def _safe_run(fid: str, pp: R.PsyParams) -> FactResult:
    fn = FACT_ID[fid]
    try:
        return fn(pp)
    except Exception as exc:                              # noqa: BLE001
        return FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                          f"raised: {exc!r}")


def control_audit(pp: Optional[R.PsyParams] = None) -> List[FactControl]:
    """逐条事实跑**双向**负控。返回记录，不改任何模型行为。

    方向 1（坏输入 => 必须红）：每条事实的 `BAD_INPUTS`
    方向 2（无关扰动 => 必须绿）：每条事实的 `NOOP_INPUTS`
    附加物证（perturbation_real）：把 no-op 扰动拿到**全部**事实下跑一遍，
      要求 >=1 条**别的**事实的 `sim` 变了 => 证「保持绿」不是**空喂**换来的恒真。
    """
    pp = pp or R.PsyParams()
    base = _run_all(pp)
    recs: List[FactControl] = []
    for fn in FACTS:
        fid = fn(pp).id
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        st_bad = [_safe_run(fid, apply_override(R.PsyParams(), ov)).status for ov in bads]
        n_red = sum(1 for s in st_bad if s in RED_STATUSES)
        n_fail = sum(1 for s in st_bad if s == "FAIL")
        n_green = 0
        witnesses: List[str] = []
        for ov in noops:
            r_np = _safe_run(fid, apply_override(R.PsyParams(), ov))
            if r_np.status == "PASS":
                n_green += 1
            # —— 这条扰动**真的动过什么**吗？（拿它跑全部事实，看谁变了）
            # ⚠ 判据用**别的**事实当物证（排除本条自己）：若只有本条自己的 sim 变了，
            #   「无关扰动」这句话就没有被证明 —— 它只是「相关的扰动碰巧没让断言红」。
            cur = _run_all(apply_override(R.PsyParams(), ov))
            changed = [k for k in base
                       if k != fid and k in cur and cur[k].sim != base[k].sim]
            if changed:
                witnesses.append(",".join(sorted(changed)))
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
