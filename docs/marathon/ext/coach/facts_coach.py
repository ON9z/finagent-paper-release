"""
facts_coach.py -- 教练/组织面（D15）的**可证伪断言**。

每条 fact 是 `check(cp: CoachParams) -> FactResult`，形如
    assert_fact(name, source, simulated, published, tolerance)

状态语义（与 A3 的 `sim/facts.py` 逐字一致）
    PASS  : |sim - published| 在容差内（数值一律**双向**夹逼）
    FAIL  : 超出容差 / 被断言的那条命题不成立
    SKIP  : 已知前提不满足（⛔ 绝不静默变成 PASS）
    ERROR : 依赖不可用 / 抛异常（⛔ 绝不静默变成 PASS）
SKIP 与 ERROR 都会让整轮非绿。见 run_coach.py。

出处分级
    REPRO  : 本模型输出与**独立**发表的定量关系吻合（无拟合参数）
    CONFORM: 模型遵守一条发表参数/阈值/**结构**（⛔ 不等于"复现"）
    CALIB  : 发表值只是**标定锚**（已披露 ⇒ 该条不承重）
    PRED   : 本模型作出的**可测预测**（⛔ 没有文献值，⛔ 不许伪装成文献值）
    LIMIT  : ⭐ 本模型的一条**已量化的限制** —— 断言的是"限制确实存在、且幅度是这么多"。
             ⚠ 自退役：一旦有人补上缺失的机制，它**会变红**；`self_retires_when` 逐条记下条件。
    EVID   : ⭐ **对检索到的证据本身**的断言（⛔ 不是模型输出）——
             本包新增的一级。它让「我到底取到了什么」变成**可喂靶的字段**，
             ⛔ 不是散文（记忆 `work-style-review-output-must-be-a-field`）。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import model_coach as R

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
    bad_input_count: int = 0
    reddened_count: int = 0
    fail_count: int = 0           # 其中**强红**（status=FAIL，⛔ 不是构造层 ERROR）
    noop_count: int = 0
    noop_green_count: int = 0
    reddened: bool = True         # ⭐ 喂不红 ⇒ **必须写 False**（⛔ 不许写成 PASS）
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
# 发表值常数（⛔ **不是**模型输入 —— 它们是**期望**，故不许住进 CoachParams，
#   否则"喂靶"就会去扰动期望、变成假红。喂靶只许扰动**模型输入**。）
# ⚠ 全部 doi 已用 Crossref `api.crossref.org/works/<DOI>` **逐条复核**（HTTP 200 + 标题比对）。
# ======================================================================
PUB_SUPRATIO = ("J Strength Cond Res 2010 doi:10.1519/JSC.0b013e3181ad3373 "
                "(逐字: 'One hundred twenty-four young men were randomly assigned to groups "
                "trained under a high (HS, 1:5 coach to athlete ratio) or low (LS, 1:25) "
                "supervision ratio.' ; 'the increases were 10.22% for LS and 15.9% for HS' ; "
                "'only HS lead to a significant increase (11.8%) in knee extensor torque' ; "
                "'There were no differences between groups for the increases in bench press and "
                "leg press work volume or training attendance.')")
PUB_BENCH_HS, PUB_BENCH_LS = 15.9, 10.22
PUB_KE_HS = 11.8
PUB_RATIO = PUB_BENCH_HS / PUB_BENCH_LS                    # 1.5558…

PUB_COACHMADE = ("Br J Sports Med 2021 doi:10.1136/bjsports-2019-101963 / PMC7873414 "
                 "(逐字: 'We delivered a cluster randomised controlled trial in Australia, the "
                 "UK and Greece.' ; 'Participants were 130 coaches and 919 athletes.' ; "
                 "'Coaches in the intervention group attended two workshops' ; "
                 "'(effect size g=0.17)' … '(g=0.45)')")
PUB_MENTOR = ("Sports (Basel) 2021 doi:10.3390/sports9080116 / PMC8402535 "
              "(逐字: 'The experiment group consisted of 66 coaches (and 295 athletes) who "
              "received formal mentoring and the control group consisted of 41 coaches (and 148 "
              "athletes) who did not receive any mentoring.' ; 'the coach education programme "
              "increased coaches' perception of their relational bonds with their athletes, but "
              "this increase did not correspond with an increase in athletes' perception')")
PUB_PMCSQ_GAP = ("Front Psychol 2017 doi:10.3389/fpsyg.2017.00109 / PMC5285385 "
                 "(逐字: '256 male and female soccer players (15-17 years of age) from 17 "
                 "different teams and their coaches (n = 29)' ; 'players of both sexes perceived "
                 "the motivational climate to be significantly more performance-oriented and "
                 "significantly less mastery-oriented compared with the coaches')")
PUB_CAMP = ("Br J Sports Med 2013 doi:10.1136/bjsports-2013-092749 / PMC3903314 "
            "(逐字: 'the time course of wellness, fatigue and performance during an altitude "
            "training camp (La Paz, 3600 m)' ; '2 weeks is insufficient for restoration of "
            "physical performance in young sea-level native soccer players') "
            "⚠ **混杂**：该营在 3600 m ⇒ 低氧效应混在「营期」效应里（低氧属 D9 环境域）")
PUB_CARTQ = ("Scand J Med Sci Sports 2004 doi:10.1111/j.1600-0838.2003.00338.x "
             "(逐字: 'The purpose of the present study was to develop and validate a "
             "**self-report** instrument that measures the nature of the coach-athlete "
             "relationship.' ; 'the latent variables of coaches' and athletes' Closeness "
             "(emotions), Commitment (cognitions), and Complementarity (behaviors)')")
PUB_EDMCQ = ("Front Psychol 2022 doi:10.3389/fpsyg.2022.958444 / PMC9853961 "
             "(逐字: '9256 young sport participants' ; 'items loaded as intended by theory "
             "except for item 15' ; 'this scale (minus item 15) can be used')")
PUB_EDMCQ_LT = ("Int J Environ Res Public Health 2020 doi:10.3390/ijerph17103487 / PMC7277585 "
                "(逐字: '712 adolescents from different sport teams in Lithuanian' ; "
                "'a two-factor model (i.e., empowering and disempowering) of EDMCQ-C')")
PUB_FEEDBACK = ("Front Psychol 2020 doi:10.3389/fpsyg.2020.01444 / PMC7371850 "
                "(逐字: 'this position paper presents a practitioner-based approach') "
                "⚠ **立场论文** —— ⛔ 不给定量效应量 ⇒ 只能当**方法学**出处，⛔ 不能当剂量-响应")
PUB_INREPO = ("docs/research-20260928/marathon-training-methodology.md:773,776,784-791 "
              "(N=12 × 4 波 ; 主教练偏好稳定在 33.3%（48 次观测）; 完整率 "
              "72/66/52/38/71/68%)")

# ⭐ 复算过的两个派生量（⛔ 不是抄来的）
KE_LS_IMPLIED = PUB_KE_HS / PUB_RATIO          # 7.585…%  ← 单一标量保真**推出来**的 LS 值

# ---- ⭐⭐ 依从性（2026-10-16 用户裁定「依从性 ∈ D15」⇒ 本包新增承重锚）----
# ⚠ 这两条是**本轮新检索到**的（Europe PMC REST，HTTP 200），⛔ 不是抄 lead 的复核件：
#    Lead 在 `A2-DOMAINS-AUDIT-20261016.md:279` 的修订行里引的是 in-repo `:773,776,784-791`
#    ⇒ ⚠ 我读了那份 in-repo 件的原文（`marathon-training-methodology.md:782-793`）：
#      那些「完整率 72/66/52/38/71/68%」是**监测测量完整率**（肌腱刚度/内外负荷/疼痛/问卷），
#      该节标题逐字是「监测数据在真实场景下的『完整率崩塌』」，且**它自己**写
#      「一个反馈回路的失效，可以完全发生在『依从性』**之外**」⇒ ⛔ **那不是依从性**，
#      那是 **D14 监测/数据链**的量。⇒ 本包**不拿它充当依从性的一手锚**（见 README §11）。
PUB_ADH = ("Clin J Sport Med 2022 doi:10.1097/jsm.0000000000000936 "
           "(**Cluster-randomized controlled trial**；21 队 / 8 所高中；"
           "干预 = **60 分钟教练教育工坊** + 印刷材料 vs 只给印刷材料；"
           "399 次练习/比赛观察 · 2 个赛季 · 8 名受训数据采集员。逐字结果："
           "『difference = 0.04 [95% confidence interval (CI), 0.01-0.07], P = 0.006』(对齐提示) · "
           "『difference = 0.01 (95% CI, -0.02 to 0.04), P = 0.44』(动作指导) · "
           "『More coaches in the intervention group completed a full NMT program "
           "[OR = 4.62 (1.22, 17.50), P = 0.02]』)")
PUB_ADH_NULL = ("Clin Interv Aging 2023 doi:10.2147/cia.s389967 / PMC9910200 "
                "(52 名绝经后骨质疏松女性；教练督导方式 **电话个体(IT) vs 现场团体(GT)**，各 26；"
                "逐字：『Retention, adherence, and safety were also similar』) "
                "⚠ 该摘要**不给**依从的数值 ⇒ 只能作**零结果形状**的旁证，⛔ 不承重")
PUB_ADH_CI_HI, PUB_ADH_CI_LO = 17.50, 1.22     # 全方案完成 OR 的 95% CI 两个端点
PUB_ADH_OR = 4.62                              # 点估计


# ======================================================================
# 仪器登记（K10 的锚）—— ⭐ 落成**字段**，⛔ 不是散文
# ======================================================================
@dataclass(frozen=True)
class Instrument:
    key: str
    cn: str
    n_items_min: int      # 题项数**下界**（已读到的**最少**项数）
    n_nonloading: int     # 已发表**不按理论载荷**的题项数
    reporter: str
    src: str


INSTRUMENTS: Dict[str, Instrument] = {
    "EDMCQ_C": Instrument(
        "EDMCQ_C", "赋能/去能型动机气候问卷(教练版)", n_items_min=15, n_nonloading=1,
        reporter="运动员", src=PUB_EDMCQ),
    "CART_Q": Instrument(
        "CART_Q", "教练-运动员关系问卷", n_items_min=3, n_nonloading=0,
        reporter="运动员/教练", src=PUB_CARTQ),
    "PMCSQ_2": Instrument(
        "PMCSQ_2", "知觉动机气候问卷-2", n_items_min=2, n_nonloading=0,
        reporter="运动员/教练", src=PUB_PMCSQ_GAP),
}
# ⚠ 两个 `n_items_min` 是**下界**：本轮**未取到**逐版本题项数的**一手**字面
#   （EDMCQ-C 的 15 是从 "except for item 15" 反推的**下界**；
#    CART_Q 的 3 = 三个潜变量，⛔ 不是题项数）。⇒ 见 README §8 未核清单。


# ======================================================================
# ⭐ 两个**实现层**喂靶开关的读写口（必须定义在 `FACT_ID` 之前 ——
#    `FACT_ID` 在**模块加载期**就要跑一遍全部 fact，故这里不能是后置定义）。
# ======================================================================
# ⭐ K10 的仪器**登记表**覆盖（登记表本身在本模块 ⇒ 只改登记，⛔ 不改模型）。
_INSTR_OVERRIDE: Dict[str, int] = {}


def reset_impl_knobs() -> None:
    """把两个**实现层**喂靶开关复位（⛔ 每个 fact 开跑前都要复位 ——
    否则上一个 fact 的坏实现会**漏到**下一个 fact 上，产生**假红**）。"""
    R.reset_impl_knobs()
    _INSTR_OVERRIDE.clear()


def prescribed_scale() -> float:
    """K2 的实现开关读数（默认 1.0 = 处方序列原样透传）。"""
    return float(R.IMPL_KNOBS.get("prescribed_scale", 1.0))


def instrument_nonloading(key: str) -> int:
    k = f"{key}_n_nonloading"
    if k in _INSTR_OVERRIDE:
        return _INSTR_OVERRIDE[k]
    return INSTRUMENTS[key].n_nonloading


# ======================================================================
# K1 -- 训练营营期：2 周营结束时 TSB 仍为负（对**任何**增负营都成立）  CONFORM
# ======================================================================
def k1_camp_two_weeks_leaves_tsb_negative(cp: R.CoachParams) -> FactResult:
    sid, name = "K1", "camp_of_2_weeks_leaves_tsb_negative_for_any_uplift"
    tier, src = "CONFORM", PUB_CAMP + " ；模型侧落到 A3 的 `impulse_response`（tau1/tau2 = CANON）"
    retires = ("若 A3 的 tau1/tau2 改成 tau1 < tau2（适应快于疲劳），营末 TSB 不再为负 "
               "=> 本条变红，此时应改写成 A3 侧的新事实。")
    # ⚠⚠ B10 实伤订正：初版这里写死 `(1.05,1.25,1.50,2.00)` ⇒ **`camp_uplift` 这个旋钮
    #    根本没有进入这条断言**（喂 1.00 / 0.80 时 `sim` 字符串**逐字不变**，看上去全正常）。
    #    这是准则 16「代理量当锚点」＋准则 09「接线 ≠ 生效」的同一次发作。
    #    ⇒ 正解：把**参数自己的值**也放进被检序列（第一项 = `cp.camp_uplift`）。
    ups = [float(cp.camp_uplift), 1.05, 1.25, 1.50, 2.00]
    try:
        vals = []
        for up in ups:
            c = R.dataclasses.replace(cp, camp_uplift=up)
            st = R.camp_states(cp.camp_days, 60.0, c)
            if not st:                    # ⛔ camp_days<=0 ⇒ 空序列 ⇒ 直接判违约（⛔ 不是 ERROR）
                return _bad(sid, name, src, tier,
                            f"ups={ups} camp_days={cp.camp_days} ⇒ 营期为空序列",
                            "营期天数 >=1", ">=1",
                            "  => 营期天数 <=0 ⇒ 断言无对象（⚠ 这不是「通过」）。", retires)
            vals.append(st[-1].tsb)
        zero = R.camp_states(0, 60.0, cp)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    all_neg = all(v < 0.0 for v in vals)
    s = (f"TSB({cp.camp_days}d) @uplift {[round(u, 2) for u in ups]} = "
         f"[{', '.join(f'{v:.4f}' for v in vals)}] ; T=0 天数={len(zero)}")
    if not all_neg or len(zero) != 0:
        return _bad(sid, name, src, tier, s, "TSB<0 对每个 uplift>1 都成立", "逐点严格 <0",
                    s + "  => 营末 TSB 不再为负（或 T=0 不恒等）⇒ 与「2 周不足以恢复」矛盾。",
                    retires)
    return _ok(sid, name, src, tier, s, "2 周营不足以恢复(源研究定性)", "逐点严格 <0",
               s + "  ⭐ 断言的是**符号**且对 uplift∈{参数值}∪[1.05,2.00] **整段**成立 ⇒ "
                   "⛔ 不依赖 uplift 的**具体取值**（该旋钮只改幅度）。"
                   "⚠ 源研究在 3600 m ⇒ 低氧混杂未扣除（属 D9）。", retires)


# ======================================================================
# K2 -- 保真算子对**处方量/出勤**恒等（那条恒等式的**内容是否定**的）  CONFORM
# ======================================================================
def k2_fidelity_is_volume_neutral(cp: R.CoachParams) -> FactResult:
    sid, name = "K2", "fidelity_channel_leaves_prescribed_volume_identical"
    tier, src = "CONFORM", PUB_SUPRATIO
    retires = ("若有人把保真实现成**直接缩放处方负荷序列**（= 会改变上报的出勤/总量），"
               "本条变红 —— 而源研究**明确报告**两组处方量与出勤无差异 ⇒ 那样做与该源不符。")
    try:
        loads = M.synthetic_history()
        tr = R.op_fidelity(loads, 25.0, cp)
        tr_hi = R.op_fidelity(loads, 5.0, cp)
        same_presc = (tr.prescribed == tr_hi.prescribed == [float(w) for w in loads])
        eff_moves = (tr.effective != tr_hi.effective)
        vol_presc = sum(tr.prescribed) - sum(tr_hi.prescribed)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"prescribed(1:5) == prescribed(1:25) == loads : {same_presc} ; "
         f"Δprescribed_volume = {vol_presc:.6f} ; effective 两侧不同 : {eff_moves} ; "
         f"phi(5)={tr_hi.phi:.5f} phi(25)={tr.phi:.5f} ; 实现开关 prescribed_scale="
         f"{prescribed_scale()}")
    if not (same_presc and eff_moves and abs(vol_presc) <= 1e-12):
        return _bad(sid, name, src, tier, s, "两组处方量/出勤**无**差异", "逐位相等",
                    s + "  => 保真通道动了处方量 ⇒ 与源研究的**零结果**矛盾。", retires)
    return _ok(sid, name, src, tier, s, "两组处方量与出勤**无**差异", "逐位相等",
               s + "  ⭐ 本条的前半是 A3 线性递推下的**恒等式**（实现写的就是它宣称的公式）；"
                   "**承重的是后半**（effective 真的动了）—— 没有后半，前半是空喂、恒真。"
                   "⚠ 它**不能**证明「保真只影响强度执行」这件事**为真**，它证明的是："
                   "**任何**会动处方量的通道都会与源研究的零结果冲突。", retires)


# ======================================================================
# K3 -- 监督比 1:5 vs 1:25 的**增益比**：模型值 vs 发表值            PRED
# ======================================================================
def k3_supervision_ratio_gain_ratio(cp: R.CoachParams) -> FactResult:
    sid, name = "K3", "supervision_ratio_gain_ratio_vs_published"
    tier, src = "PRED", PUB_SUPRATIO
    retires = ("若 ρ_hi / φ_floor 被换成**有一手出处**的值（即 RATIO_RESPONSES 的 prov 从 "
               "PRED 变成 LIT），本条应改写成 REPRO。")
    try:
        rr = cp.rrs()["sup_fidelity"]
        model_ratio = rr.phi(5.0) / rr.phi(25.0)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    rel = abs(model_ratio - PUB_RATIO) / PUB_RATIO
    s = (f"phi(5)/phi(25) = {model_ratio:.5f} ; 发表 15.9/10.22 = {PUB_RATIO:.5f} ; "
         f"相对差 = {rel * 100:.2f}%  [prov={rr.prov}]")
    if rel > 0.10:
        return _bad(sid, name, src, tier, s, f"{PUB_RATIO:.5f}", "+/-10%",
                    s + "  => 模型形状偏离发表比值 > 10%。", retires)
    _hit, _tot = R.box_hit_rate(PUB_RATIO)
    return _ok(sid, name, src, tier, s, f"{PUB_RATIO:.5f}", "+/-10%",
               s + "  ⚠⚠ **本条是弱证据，必须这么读**：命中率 = **当场算**（`R.box_hit_rate`，"
                   "本数是它唯一的产出地）在 " + R.k3_box_grid() +
                   f" 的 **{_tot}** 个格子里数落在 ±10% 内的格子 ⇒ **{_hit}/{_tot} = "
                   f"{_hit / _tot * 100:.1f}%**。⇒ 「能对上」不是罕见的。"
                   "⚠ 且两个参数是在**已读到 1:5/1:25 这个设计之后**选的 ⇒ ⛔ 不是盲预测 "
                   "⇒ 本条**只能是 PRED**，⛔ 不许写成 REPRO（准则 02/08）。", retires)


# ======================================================================
# K4 -- 单一标量保真通道**无法**同时对上两个结局                  LIMIT
# ======================================================================
def k4_single_scalar_fidelity_cannot_fit_both_outcomes(cp: R.CoachParams) -> FactResult:
    sid, name = "K4", "one_scalar_fidelity_cannot_reconcile_bench_and_knee_outcomes"
    tier, src = "LIMIT", PUB_SUPRATIO
    retires = ("把 `mg_specific` 设成非零（= 给模型补上**肌肉群特异性**保真）时，本条变红，"
               "此时应改写成带肌群维度的 REPRO/PRED 断言。")
    try:
        implied_ke_ls = KE_LS_IMPLIED
        observable_gap = implied_ke_ls                      # 与 0 的差（LS 报告为不显著）
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"mg_specific={cp.mg_specific} ; 由发表的 bench 比值反推出的 LS 膝伸效应 = "
         f"11.8/{PUB_RATIO:.4f} = {implied_ke_ls:.3f}% ; 源研究报告 LS 膝伸**不显著**")
    if cp.mg_specific != 0.0:
        return _bad(sid, name, src, tier, s,
                    "模型**没有**肌群轴 ⇒ 单一标量必须同时解释两个结局",
                    "mg_specific == 0.0",
                    s + "  => 模型已具备肌群特异性 ⇒ 本条限制不再成立（按 self_retires_when 改写）。",
                    retires)
    return _ok(sid, name, src, tier, s,
               "bench: 两组都显著(10.22% / 15.9%) ; 膝伸: **只有** HS 显著(11.8%)",
               "mg_specific == 0.0",
               s + f"  ⭐ 单一标量保真若对上 bench（比值 {PUB_RATIO:.4f}），就**必然**推出 "
                   f"LS 膝伸 ≈ {implied_ke_ls:.2f}% —— 而源研究报它**不显著**。"
                   "⇒ 两个结局**不能**被一个标量同时容纳。"
                   "⚠ **未核**：源摘要**没有给** LS 膝伸的点估计（只说「not significant」），"
                   "故「7.59% 应当显著」是**我的推断**，⛔ 不是源的字面（准则 08）。", retires)


# ======================================================================
# K5 -- 报告者系统偏置：运动员侧**低于**教练侧（掌握导向尺度上）    REPRO
# ======================================================================
def k5_reporter_offset_is_signed(cp: R.CoachParams) -> FactResult:
    sid, name = "K5", "reporter_offset_nonzero_and_signed"
    tier, src = "REPRO", PUB_PMCSQ_GAP
    retires = ("若 rep_delta_ath 变成 0（两侧无系统偏置），本条变红 —— 但那与 PMC5285385 矛盾。")
    try:
        r0 = R.reporter_climate(0.0, cp)
        r4 = R.reporter_climate(4.0, cp)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"gap(intent=0)={r0.gap:.4f} gap(intent=4)={r4.gap:.4f} ; "
         f"rep_delta_ath={cp.rep_delta_ath}")
    bad = (abs(r0.gap) <= 1e-12) or (r0.gap >= 0.0) or (abs(r0.gap - r4.gap) > 1e-12)
    if bad:
        return _bad(sid, name, src, tier, s,
                    "运动员侧在掌握导向上**显著低于**教练侧（has a SIGN）",
                    "gap 严格 <0 且 |gap|>0 且与 intent 无关",
                    s + "  => 偏置为零/符号相反/随意图漂移。", retires)
    return _ok(sid, name, src, tier, s,
               "运动员侧 more performance-oriented / less mastery-oriented（双向差都有）",
               "gap 严格 <0 且 |gap|>0 且与 intent 无关",
               s + f"  ⭐ 一手：256 名球员 / 17 队 / 29 名教练**同时**填同一份问卷，"
                   f"两侧**显著不同**且**方向一致**（球员更成绩导向、更不掌握导向）。"
                   f"⚠ 幅度 {abs(r0.gap)} 是 **PRED**（源只给「显著」，⛔ 不给效应量）"
                   f"⇒ 承重的是**符号与非零**，⛔ 不是幅度。", retires)


# ======================================================================
# K6 -- 报告者**解耦**：教练侧动了，运动员侧**逐位不动**              REPRO
# ======================================================================
def k6_reporter_coupling_is_zero(cp: R.CoachParams) -> FactResult:
    sid, name = "K6", "reporter_channels_are_decoupled"
    tier, src = "REPRO", PUB_MENTOR
    retires = ("若 rep_coupling 变成非零（两侧耦合），本条变红 —— 但那与 PMC8402535 的"
               "「教练侧升、运动员侧没升」矛盾。")
    try:
        shift = R.workshop_intent(2, cp)          # 教练教育方案 ⇒ **教练侧自评**的位移
        b = R.reporter_climate(0.0, cp, coach_report_shift=0.0)
        a = R.reporter_climate(0.0, cp, coach_report_shift=shift)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    d_coach = a.coach - b.coach
    d_ath = a.athlete - b.athlete
    s = (f"rep_coupling={cp.rep_coupling} ; 教练侧位移={shift:.5f} ; "
         f"Δcoach={d_coach:.5f} Δathlete={d_ath:.5f}")
    bad = (d_coach <= 0.0) or (abs(d_ath) > 1e-12)
    if bad:
        return _bad(sid, name, src, tier, s,
                    "教练侧**升**、运动员侧**不动**（解耦）",
                    "Δcoach > 0 恰好 ; |Δathlete| == 0 恰好",
                    s + "  => 两侧耦合（或教练侧没动）⇒ 与导师计划的一手结果矛盾。", retires)
    return _ok(sid, name, src, tier, s,
               "教练教育方案**提高**了教练自评的关系联结，而**不对应**运动员侧的提高",
               "Δcoach > 0 恰好 ; |Δathlete| == 0 恰好",
               s + "  ⭐ 一手：实验组 66 教练/295 运动员 vs 对照组 41 教练/148 运动员，1 年；"
                   "源研究逐字说教练侧升而运动员侧**未对应上升**。"
                   "⚠ 源研究未报效应量/CI ⇒ 承重的是**解耦这一结构**，⛔ 不是幅度。", retires)


# ======================================================================
# K7 -- 营末到 TSB>0 需要一段**减量**（营本身给不出正 TSB）           REPRO
# ======================================================================
def k7_camp_needs_taper_to_reach_positive_tsb(cp: R.CoachParams) -> FactResult:
    sid, name = "K7", "camp_alone_never_gives_positive_tsb_within_its_own_length"
    tier, src = "REPRO", PUB_CAMP + " ；营后放行到 A3 的同一递推（无新参数）"
    retires = ("若 A3 的 tau1/tau2 改变到「营期内即可翻正」，本条变红。")
    try:
        camp = R.camp_states(cp.camp_days, 60.0, cp)
        camp_min_tsb = min(x.tsb for x in camp)
        T_first = None
        for T in range(1, 60):
            post = R.camp_states(cp.camp_days, 60.0, cp, taper_days=T)
            if post[-1].tsb > 0.0:
                T_first = T
                break
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"营期内 TSB 全为负: min={camp_min_tsb:.4f} ; 营后首次 TSB>0 的减量时长 "
         f"T* = {T_first} d (减量负荷比 {cp.camp_taper_f})")
    if not (camp_min_tsb < 0.0) or T_first is None:
        return _bad(sid, name, src, tier, s, "营本身给不出正 TSB；必须减量", "营期内 min TSB < 0",
                    s + "  => 营期内就出现了正 TSB（或 60 d 减量仍翻不正）。", retires)
    return _ok(sid, name, src, tier, s, "营本身给不出正 TSB；必须减量", "营期内 min TSB < 0",
               s + "  ⭐ 全部由 A3 的 tau1/tau2 决定，**无新增拟合参数**；"
                   "`camp_taper_f` 只改 T* 的位置，⛔ 不改「营期内恒负」这个符号结论。"
                   "⚠ `camp_taper_f=0.55` 是 PRED（源研究不给减量方案）。", retires)


# ======================================================================
# K8 -- 类别分离是**结构性**的（kind 与 src_kind 必须自洽）           CONFORM
# ======================================================================
def k8_vocab_kind_src_consistency(cp: R.CoachParams) -> FactResult:
    sid, name = "K8", "vocab_kind_and_src_kind_are_consistent_and_both_kinds_exist"
    tier, src = "CONFORM", ("A2-ontology-units.md:144（控制量判据）; "
                            + PUB_CARTQ + " ('a self-report instrument')")
    retires = ("若将来有名字被合法地标成 SELF_REPORT + CTRL（= 自评量同时是控制量），"
               "本条变红；那需要一条新的、更细的判据。")
    try:
        bad_kinds, bad_src, incons = [], [], []
        for v in R.COACH_VOCAB:
            k = R.kind_of(v.sym, cp)
            sk = v.src_kind
            if k not in R.VOCAB_KINDS:
                bad_kinds.append(f"{v.sym}={k}")
            if sk not in R.VOCAB_SRC_KINDS:
                bad_src.append(f"{v.sym}={sk}")
            # ⭐ 自洽规则：源头是**自评问卷** ⇒ 它**不能**是控制量
            if sk == "SELF_REPORT" and k == "CTRL":
                incons.append(v.sym)
        st = R.vocab_stats()
        kinds_present = {k for k in st["by_kind"] if st["by_kind"][k] > 0}
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"n={st['n']} 组={st['groups']} ; kind 分布={st['by_kind']} ; "
         f"非法 kind={len(bad_kinds)} 非法 src_kind={len(bad_src)} ; "
         f"自评却标成 CTRL 的={len(incons)}{incons if incons else ''}")
    ok = (not bad_kinds) and (not bad_src) and (not incons) and \
        {"CTRL", "OBS"} <= kinds_present
    if not ok:
        return _bad(sid, name, src, tier, s,
                    "全部 kind 合法 · SELF_REPORT⇒非CTRL · CTRL 与 OBS 都存在",
                    "字段级（可喂靶）",
                    s + "  => 标签不自洽，或 CTRL/OBS 有一类缺席。", retires)
    return _ok(sid, name, src, tier, s,
               "全部 kind 合法 · SELF_REPORT⇒非CTRL · CTRL 与 OBS 都存在",
               "字段级（可喂靶）",
               s + "  ⭐ 「分开标」这件事**可被喂靶**：喂 "
                   "`{\"vocab_override\": {\"CARTQ_close\": \"GUESS\"}}` ⇒ kind 非法 ⇒ 变红；"
                   "喂 `{\"vocab_override\": {\"CARTQ_close\": \"CTRL\"}}` ⇒ 自评却成控制量 ⇒ 变红。", retires)


# ======================================================================
# K9 -- 工作坊剂量：端点**恰好**、且饱和点以下**严格**单调            PRED
# ======================================================================
def k9_workshop_dose_saturates(cp: R.CoachParams) -> FactResult:
    sid, name = "K9", "workshop_dose_has_exact_endpoints_and_strict_monotone_prefix"
    tier, src = "PRED", PUB_COACHMADE
    retires = ("若 n_ws 被换成**带一手剂量-响应**的处方（如逐场次的效应量），本条应改写成 REPRO。")
    try:
        d0 = R.workshop_intent(0, cp)
        seq = [R.workshop_intent(n, cp) for n in range(0, cp.ws_n_sat + 3)]
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    strict = all(seq[i] < seq[i + 1] for i in range(cp.ws_n_sat - 1)) if cp.ws_n_sat >= 2 else True
    sat_ok = all(abs(seq[i] - cp.ws_dmax) <= 1e-12 for i in range(cp.ws_n_sat, len(seq)))
    s = (f"Δ(n)={[round(x, 4) for x in seq]} ; n_sat={cp.ws_n_sat} ; "
         f"d(0)={d0} 恰好0={d0 == 0.0} ; 饱和段恒定={sat_ok} ; 饱和前严格单调={strict}")
    if not (d0 == 0.0 and sat_ok and strict):
        return _bad(sid, name, src, tier, s, "端点恰好 + 饱和前严格单调", "恰好 0 / 恰好 dmax / 严格 <",
                    s + "  => 剂量核的端点或单调性破了。", retires)
    return _ok(sid, name, src, tier, s, "端点恰好 + 饱和前严格单调", "恰好 0 / 恰好 dmax / 严格 <",
               s + "  ⭐ 一手只给**一个点**（CoachMADE：2 场工作坊）⇒ 曲线的形状是 **PRED**；"
                   "⚠ `ws_dmax=0.45` 是 **CALIB**（照 CoachMADE 的 g=0.45 取锚，⛔ 不同量纲，"
                   "只作标定）⇒ 承重的是**端点与单调性**，⛔ 不是那个数。", retires)


# ======================================================================
# K10 -- 仪器带**已知**的失效题项（测量侧缺陷，教练控制不了）        CONFORM
# ======================================================================
def k10_instrument_has_known_nonloading_item(cp: R.CoachParams) -> FactResult:
    sid, name = "K10", "climate_instrument_carries_a_known_nonloading_item"
    tier, src = "CONFORM", PUB_EDMCQ
    retires = ("若该量表被修订（item 15 修正后重发）并取到一手修订说明，本条应改写。")
    try:
        inst = INSTRUMENTS["EDMCQ_C"]
        n_items, n_bad = inst.n_items_min, instrument_nonloading("EDMCQ_C")
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"EDMCQ-C: 题项下界 n_items_min={n_items} ; 已发表不按理论载荷的题项数={n_bad} ; "
         f"报告者={inst.reporter}")
    if not (n_bad >= 1 and n_items >= n_bad):
        return _bad(sid, name, src, tier, s, "至少 1 个题项不按理论载荷", "n_nonloading >= 1",
                    s + "  => 仪器无已知失效题项 ⇒ 与 PMC9853961 矛盾。", retires)
    return _ok(sid, name, src, tier, s, "至少 1 个题项不按理论载荷", "n_nonloading >= 1",
               s + f"  ⭐ 一手：9256 名青少年、5 种语言、两个时点 —— 源研究逐字 "
                   f"'items loaded as intended by theory **except for item 15**'，"
                   f"并建议用**去掉 item 15 的版本**。"
                   f"⇒ ⭐ 「测量到的气候」里有一个教练**下不了决定**的仪器噪声项。"
                   f"⚠ 题项总数 {n_items} 是**从\"item 15\"反推的下界**，⛔ 不是读到的题项数。", retires)


# ======================================================================
# K11 -- ⭐⭐ 关系簇里**一个控制量都没有**（本域存在的理由）           CONFORM
# ======================================================================
def k11_relationship_cluster_has_no_control_quantity(cp: R.CoachParams) -> FactResult:
    sid, name = "K11", "relationship_cluster_contains_zero_control_quantities"
    tier, src = "CONFORM", ("A2-ontology-units.md:144（控制量判据）; " + PUB_CARTQ +
                            " ; " + PUB_PMCSQ_GAP + " ; " + PUB_MENTOR)
    retires = ("若关系簇里出现一个**真正**由教练事前决定的量（且带一手定量锚），本条变红，"
               "此时 D15 的答案从「关系簇无控制量」改成「有，且有多少条」。")
    try:
        rel = [v.sym for v in R.COACH_VOCAB if v.group == "A关系"]
        rel_ctrl = sorted(s for s in rel if R.kind_of(s, cp) == "CTRL")
        rel_bad_src = sorted(s for s in rel if R.src_kind_of(s) != "SELF_REPORT"
                             and R.src_kind_of(s) != "INSTRUMENT")
        org = [v.sym for v in R.COACH_VOCAB if v.group == "C组织"]
        org_ctrl = sorted(s for s in org if R.kind_of(s, cp) == "CTRL")
        beh = [v.sym for v in R.COACH_VOCAB if v.group == "B行为"]
        beh_ctrl = sorted(s for s in beh if R.kind_of(s, cp) == "CTRL")
        dep = [v.sym for v in R.COACH_VOCAB if v.group == "D依从性"]
        dep_ctrl = sorted(s for s in dep if R.kind_of(s, cp) == "CTRL")
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"A关系 n={len(rel)} ⇒ CTRL 数 = **{len(rel_ctrl)}** ; "
         f"C组织 n={len(org)} ⇒ CTRL 数 = {len(org_ctrl)} ; "
         f"B行为 n={len(beh)} ⇒ CTRL 数 = {len(beh_ctrl)} {beh_ctrl} ; "
         f"D依从性 n={len(dep)} ⇒ CTRL 数 = {len(dep_ctrl)} {dep_ctrl}")
    ok = ((len(rel_ctrl) == 0) and (len(org_ctrl) >= 1)
          and (len(dep_ctrl) >= 1) and (not rel_bad_src))
    if not ok:
        return _bad(sid, name, src, tier, s,
                    "A关系簇 CTRL 数 == 0 且 C组织簇 CTRL 数 >= 1 且 D依从性簇 CTRL 数 >= 1 "
                    "且关系簇源头都是自评/仪器",
                    "恰好 0（关系簇）/ >=1（组织簇）/ >=1（依从簇）",
                    s + "  => 关系簇里出现了控制量（或来源标签不是自评/仪器），"
                        "或依从簇的控制量全被抹掉了（用户 2026-10-16 裁定依从性 ∈ D15）。", retires)
    return _ok(sid, name, src, tier, s,
               "关系簇源头是**自评问卷** ⇒ 教练下不了这个决定 ⇒ 只能是 OBS",
               "恰好 0（关系簇）/ >=1（组织簇）/ >=1（依从簇）",
               s + "  ⭐ **这是本包的结论句，且它是一条会红的断言**（⛔ 不是散文）："
                   "喂 `{\"vocab_override\": {\"CARTQ_close\": \"CTRL\"}}` ⇒ 关系簇那一半变红；"
                   "喂 `{\"vocab_override\": {\"adherence_a\": \"OBS\", \"n_psy_ses\": \"OBS\"}}` "
                   "⇒ 依从簇那一半变红。"
                   "⚠ 同时：**组织簇有**控制量（`C组织` CTRL 数 >= 1）⇒ D15 **不是整域无控制量**，"
                   "而是**分裂**：关系/行为「风格」面是 OBS，组织/剂量面是 CTRL。"
                   "⚠ **2026-10-16 用户裁定「依从性 ∈ D15」** ⇒ 依从簇（`D依从性`）"
                   "从「外来指针」变成**本域的量**，本条据此**新增了第三个合取项**"
                   "（`D依从性` CTRL 数 >= 1）—— 让那条裁决本身可喂红。", retires)


# ======================================================================
# K12 -- 检索证据：**没有**取到「教练行为 → 耐力/马拉松成绩」的 RCT   EVID
# ======================================================================
def k12_no_endurance_outcome_rct_retrieved(cp: R.CoachParams) -> FactResult:
    sid, name = "K12", "no_coach_behaviour_to_endurance_outcome_rct_was_retrieved"
    tier, src = "EVID", PUB_SUPRATIO + " ; " + PUB_CAMP + " ; " + PUB_COACHMADE
    retires = ("若检索到「教练行为/组织 → 耐力或马拉松**成绩**」的 RCT（带效应量与 CI），"
               "把 `endurance_outcome_found` 置 True ⇒ 本条变红 ⇒ 应改写成那条 RCT 的 fact。")
    try:
        found = cp.endurance_outcome_found
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"endurance_outcome_found={found} ; 本轮取到的三个定量锚的结局是: "
         f"1RM/膝伸力矩(抗阻,非耐力) · 高原营表现(混杂低氧) · "
         f"意愿/知识/知觉(非成绩)")
    if found:
        return _bad(sid, name, src, tier, s, "未取到耐力成绩结局的教练干预 RCT",
                    "found == False",
                    s + "  => 已取到 ⇒ 按 self_retires_when 改写成那条 RCT 的 fact。", retires)
    return _ok(sid, name, src, tier, s, "未取到耐力成绩结局的教练干预 RCT",
               "found == False",
               s + "  ⚠ **这是「本轮未取到」，⛔ 不是「文献里没有」**（准则 07/08）。"
                   "检索通路只用了 Europe PMC REST + 仓内已检索件。", retires)


# ======================================================================
# K13 -- ⭐ 复核 lead 的判决：CoachMADE 摘要里**有 g、没有 CI**        EVID
# ======================================================================
def k13_coachmade_abstract_has_effect_sizes_but_no_ci(cp: R.CoachParams) -> FactResult:
    sid, name = "K13", "coachmade_abstract_reports_effect_sizes_but_zero_ci_markers"
    tier, src = "EVID", PUB_COACHMADE
    retires = ("若读到**全文/结果表**并取到 CI，本条变红 ⇒ 复活条件的「CI」那一半才算兑现。")
    try:
        n_ci, n_es = cp.cm_abstract_ci_count, cp.cm_abstract_es_count
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"摘要里 CI 记号(`CI`/`95%`/`confidence interval`) = {n_ci} ; "
         f"效应量记号(`(g=…)`) = {n_es}")
    if not (n_ci == 0 and n_es >= 6):
        return _bad(sid, name, src, tier, s, "摘要: 效应量 >=6 且 CI 记号 ==0",
                    "恰好 0（CI）/ >=6（效应量）",
                    s + "  => 摘要里出现了 CI（或效应量不足）⇒ 按 self_retires_when 改写。", retires)
    return _ok(sid, name, src, tier, s, "摘要: 效应量 >=6 且 CI 记号 ==0",
               "恰好 0（CI）/ >=6（效应量）",
               s + "  ⚠⚠ **这一条与 lead 的复核件 §4 判词不同，必须明写**："
                   "`A2-DOMAINS-D15-revival-check-20261016.md` §4 的表格把「**带效应量与 CI**」"
                   "判为 ✅ 一手满足。实测：**效应量**那一半满足（g=0.17…0.45，共 6 个），"
                   "**CI** 那一半在**摘要层**为 **0**（正则 `\\b(CI|95\\s*%|confidence interval)\\b` "
                   "零命中）。⇒ 复活条件按字面**只兑现了一半**。"
                   "⚠ 复核件自己 §5.1 已标「未读正文/结果表」⇒ CI 可能在全文里，"
                   "⛔ 但**摘要层没有**，且**我也没有读全文**。"
                   "⇒ 结论：**「CI 已满足」这句在摘要层不成立**（准则 08：未核就写未核）。", retires)


# ======================================================================
# K14 -- ⭐ 教练教育工作坊剂量 → 依从（OR）：端点**恒等** + 落进发表 CI   PRED
#   ⚠ 本条是 2026-10-16 用户裁定「依从性 ∈ D15」之后**新增**的承重点。
# ======================================================================
def k14_workshop_dose_to_adherence(cp: R.CoachParams) -> FactResult:
    sid, name = "K14", "coach_education_dose_to_adherence_has_exact_unit_endpoint_and_saturates"
    tier, src = "PRED", PUB_ADH
    retires = ("若取到**多剂量点**的『教练教育 → 依从』研究（≥2 个工作时长档），"
               "曲线形状就有了一手锚 ⇒ 本条应改写成 REPRO。")
    tol = f"恰好 1（d=0）/ 恰好 or_sat（饱和）/ 落在发表 CI [{PUB_ADH_CI_LO},{PUB_ADH_CI_HI}] 内"
    # ⚠ d_sat_min<=0 ⇒ 剂量核的两个恒等式都**无定义** ⇒ 显式判违约
    #   （⛔ 不是让它抛除零去变 ERROR —— ERROR 只证明验证器在工作，⛔ 不证明断言会假）
    if not (float(cp.w_d_sat_min) > 0.0):
        return _bad(sid, name, src, tier,
                    f"w_d_sat_min={cp.w_d_sat_min} ⇒ 饱和点不在正剂量上",
                    "OR(d) 有两个恒等端点", tol,
                    "饱和剂量 <= 0 ⇒ OR(d) 的两个端点恒等式都无定义 ⇒ 违约。", retires)
    # ⚠⚠ 实测（2026-10-16）：不写这一行的话，`w_or_sat=1.0` 会在 `OddsDose.__post_init__`
    #   抛 ValueError ⇒ 被判成 **ERROR**，而 ERROR 只证明「验证器在工作」，
    #   ⛔ 不证明「这条断言是假的」。而这里的语义**是**「工作坊毫无效果 ⇒ OR 塌成 1
    #   ⇒ 它掉出发表的 95% CI (1.22,17.50)」—— 那是一句**结构合法的假命题** ⇒ 必须是 FAIL。
    if not (float(cp.w_or_sat) > 1.0):
        return _bad(sid, name, src, tier,
                    f"w_or_sat={cp.w_or_sat} ⇒ OR 不增（工作坊无效果）",
                    "OR(60) 落在发表 CI 内", tol,
                    "饱和 OR <= 1 ⇒ OR(60) <= 1 < 1.22 ⇒ 掉出发表的 95% CI ⇒ 违约。", retires)
    try:
        d_sat = float(cp.w_d_sat_min)
        o0 = R.adh_or_at(0.0, cp)
        o_sat = R.adh_or_at(d_sat, cp)
        o_far = R.adh_or_at(2.0 * d_sat, cp)
        o_pub = R.adh_or_at(60.0, cp)
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    in_ci = PUB_ADH_CI_LO <= o_pub <= PUB_ADH_CI_HI
    s = (f"OR(0)={o0} 恰好1={o0 == 1.0} ; OR(d_sat={d_sat:g})={o_sat:g} "
         f"恰好饱和={o_sat == float(cp.w_or_sat)} ; OR(2*d_sat)={o_far:g} "
         f"仍饱和={o_far == float(cp.w_or_sat)} ; OR(60min)={o_pub:g} "
         f"落在发表 CI 内={in_ci}")
    if not (o0 == 1.0 and o_sat == float(cp.w_or_sat) and o_far == float(cp.w_or_sat) and in_ci):
        return _bad(sid, name, src, tier, s, "两个恒等端点 + 落进发表 CI", tol,
                    s + "  => 剂量核的端点恒等破了，或 OR(60) 掉出发表的 95% CI。", retires)
    return _ok(sid, name, src, tier, s, "两个恒等端点 + 落进发表 CI", tol,
               s + "  ⚠⚠ **本条是弱证据，必须这么读（照 K3 的同一套披露）**："
                   f"① `w_or_sat={cp.w_or_sat:g}` 是**从一手的点估计读来的** ⇒ ⛔ 不是盲预测 "
                   f"⇒ 本条**只能是 PRED**；② 那个 CI **宽达 "
                   f"{PUB_ADH_CI_HI / PUB_ADH_CI_LO:.2f}×**（{PUB_ADH_CI_LO}–{PUB_ADH_CI_HI}）"
                   f"⇒ or_sat 在这一整段区间里取任何值都「命中」⇒ **命中本身几乎不含信息**；"
                   "③ 所以承重的是**两个端点恒等**（⛔ 不是那个数）：`OR(0)==1` 是**逻辑必然**"
                   "（不给干预 ⇒ 无优势差），而 `OR(d≥d_sat)==or_sat` 是**形状自我约束**。", retires)


# ======================================================================
# K15 -- ⭐⭐ 该 RCT 是**两侧的**且**带 95% CI**（复活条件的字面兑现）    EVID
#   ⚠ 这是本包**第一条**让 D15 复活条件「带效应量**与 CI**」按**字面**成立的事实。
#   ⚠ 对照 K13：CoachMADE 摘要 = 6 个效应量 · **0** 个 CI ⇒ 那一条只兑现一半。
# ======================================================================
def k15_rct_is_two_sided_with_ci(cp: R.CoachParams) -> FactResult:
    sid, name = "K15", "coach_education_rct_is_two_sided_and_carries_95pct_ci"
    tier, src = "EVID", PUB_ADH
    retires = ("若取到该 RCT 的**全文/结果表**并发现两个通道都显著（或都不显著），本条变红。")
    try:
        c_lo, c_hi = float(cp.adh_cue_ci[0]), float(cp.adh_cue_ci[1])
        i_lo, i_hi = float(cp.adh_instr_ci[0]), float(cp.adh_instr_ci[1])
        o_lo, o_hi = float(cp.adh_full_or_ci[0]), float(cp.adh_full_or_ci[1])
    except Exception as exc:                              # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    cue_null = c_lo <= 0.0 <= c_hi          # 对齐提示：差 0.04 [0.01,0.07] ⇒ **排除 0**
    ins_null = i_lo <= 0.0 <= i_hi          # 动作指导：差 0.01 [-0.02,0.04] ⇒ **跨 0**
    or_null = o_lo <= 1.0 <= o_hi           # 全方案 OR 4.62 (1.22,17.50) ⇒ **排除 1**
    wells = (c_hi > c_lo) and (i_hi > i_lo) and (o_hi > o_lo)
    s = (f"对齐提示 CI=({c_lo:g},{c_hi:g}) 跨0={cue_null} ; "
         f"动作指导 CI=({i_lo:g},{i_hi:g}) 跨0={ins_null} ; "
         f"全方案 OR CI=({o_lo:g},{o_hi:g}) 跨1={or_null} ; 区间良性={wells}")
    if not ((not cue_null) and ins_null and (not or_null) and wells):
        return _bad(sid, name, src, tier, s,
                    "恰好一个通道跨 0（对齐提示排除 0 · 动作指导跨 0 · OR 排除 1）",
                    "not cue_null and ins_null and not or_null",
                    s + "  => 该 RCT 不再是「一侧动、一侧不动」的两侧形状（或区间端点退化）。", retires)
    return _ok(sid, name, src, tier, s,
               "该 RCT 摘要逐字带 95% CI，且两个通道一显一不显",
               "not cue_null and ins_null and not or_null",
               s + "  ⭐⭐ **本条的用途是给 D15 的复活条件对账**："
                   "`A2-DOMAINS-AUDIT-20261016.md:277` 的复活条件逐字要求"
                   "「**带效应量与 CI** 的教练/组织干预研究」——"
                   "本条实测：这份 **cluster-RCT** 的摘要里，"
                   "**效应量**与 **95% CI** 两者**都在**（3 个区间全是逐字从摘要抄的）"
                   "⇒ ⭐ 复活条件按**字面**成立。"
                   "⚠ 但它同时是**两侧**的：『提供对齐提示』动了（0.04 [0.01,0.07]，P=0.006），"
                   "『提供动作指导』**没动**（0.01 [−0.02,0.04]，P=0.44）"
                   "⇒ ⛔ 不许把「教练教育有效」推广成「教练行为全线抬升」"
                   "（准则：净额为正 ⛔ 不等于处处为正）。"
                   "⚠ 与 K13 对照：CoachMADE 摘要 = 6 个效应量 · **0** 个 CI ⇒ 那一条只兑现一半；"
                   "本条是**同一个复活条件的另一半**，锚在**另一份**研究上。", retires)


# ======================================================================
FACTS = [
    k1_camp_two_weeks_leaves_tsb_negative,
    k2_fidelity_is_volume_neutral,
    k3_supervision_ratio_gain_ratio,
    k4_single_scalar_fidelity_cannot_fit_both_outcomes,
    k5_reporter_offset_is_signed,
    k6_reporter_coupling_is_zero,
    k7_camp_needs_taper_to_reach_positive_tsb,
    k8_vocab_kind_src_consistency,
    k9_workshop_dose_saturates,
    k10_instrument_has_known_nonloading_item,
    k11_relationship_cluster_has_no_control_quantity,
    k12_no_endurance_outcome_rct_retrieved,
    k13_coachmade_abstract_has_effect_sizes_but_no_ci,
    k14_workshop_dose_to_adherence,
    k15_rct_is_two_sided_with_ci,
]

FACT_ID = {fn(R.CoachParams()).id: fn for fn in FACTS}

# ⭐ 事实条数的**下界**（= 本包实测条数）。⛔ 不加下界的计数闸塌到 1 也全绿 ——
#   而 `13/13 PASS` 里的 13 是 `len(FACTS)`（**相对量**）：某条 fact 若被
#   **条件性静默移除**，就会打成 `12/12 PASS` **仍然全绿**。⇒ 条数本身必须是一条**会红的断言**。
#   形状照 `docs/marathon/ext/recovery/facts_recovery.py` 的 FACTS_FLOOR。
#   ⚠ 2026-10-16：13 → **15**（用户裁定「依从性 ∈ D15」后新增 K14/K15）。
FACTS_FLOOR = 15


# ======================================================================
# 喂靶：每条 fact 的**具名坏输入**（准则 10）
#   ⚠ 只许扰动**模型输入**（CoachParams / M.Params），⛔ 不许扰动**期望值**（PUB_* 是期望）。
#   ⚠⚠ 每条至少要有**一条**给 status=FAIL 的（⛔ 只靠构造层 ERROR 变红 = 断言从未被证明会红）。
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict]] = {
    # K1: camp_uplift<=1 ⇒ 营不是"增负营" ⇒ 营末 TSB 不再为负（结构合法，FAIL）
    #     camp_days<=0 ⇒ 空序列 ⇒ **显式判违约**（⛔ 不是让它抛 IndexError 变 ERROR）
    "K1":  [{"camp_uplift": 1.00}, {"camp_uplift": 0.80}, {"camp_days": 1},
            {"camp_days": 0}, {"tau1": 5.0, "tau2": 12.0}],
    # K2: 没有旋钮能让"处方量恒等"破 —— 故喂一个**改实现**的开关（prescribed_scale）
    "K2":  [{"prescribed_scale": 1.20}],
    # K3: 三个 PRED 参数各推一个方向（都结构合法 ⇒ FAIL）
    #   ⚠ 实测：rho_hi=10 给出 6.5% ⇒ **仍在容差内**（⛔ 不是红）⇒ 必须压到 8.0（13.2%）
    #   ⚠ 还要走一遍 rr_override 路径（⛔ 否则那条覆盖通道是**从未被驱动过**的死代码）
    "K3":  [{"rho_hi": 8.0}, {"phi_floor": 0.90}, {"rho_lo": 20.0},
            {"rr_override": {"sup_fidelity": {"rho_hi": 8.0}}}],
    # K4: 补上肌群轴 ⇒ 限制不再成立
    "K4":  [{"mg_specific": 0.50}],
    # K5: 偏置置零 / 反号
    "K5":  [{"rep_delta_ath": 0.0}, {"rep_delta_ath": 0.40}],
    # K6: 加上耦合 ⇒ 运动员侧也会动
    "K6":  [{"rep_coupling": 0.50}],
    # K7: 让营期内就翻正（tau1 远小于 tau2）；或减量期**不减量**（taper_f=1）
    "K7":  [{"tau1": 2.0, "tau2": 12.0}, {"camp_taper_f": 1.0}],
    # K8: 非法 kind / 自评却标 CTRL
    "K8":  [{"vocab_override": {"CARTQ_close": "GUESS"}},
            {"vocab_override": {"CARTQ_close": "CTRL"}}],
    # K9: 剂量核塌成**恒零**（工作坊毫无效果）⇒ 饱和前的严格单调不成立
    #   ⚠ 实测：ws_n_sat=1 给出**空**严格单调区间 ⇒ range(0,0) 为空 ⇒ 恒真 ⇒ ⛔ 不算红。
    #   ws_n_sat=0 ⇒ 端点恒等被破（d(0) = dmax ≠ 0）⇒ 红
    "K9":  [{"ws_dmax": 0.0}, {"ws_n_sat": 0}],
    # K10: 抹掉失效题项 ⇒ 与 PMC9853961 矛盾（喂靶面是仪器登记表）
    "K10": [{"edmcq_nonloading_override": 0}],
    # K11: 把关系簇的一个名字改成控制量；或把依从簇的**全部**控制量抹掉
    #   ⚠ 抹**一条**不够（`n_psy_ses` 还是 CTRL ⇒ 仍 >= 1 ⇒ ⛔ 不会红）⇒ 必须抹到 0 条。
    "K11": [{"vocab_override": {"CARTQ_close": "CTRL"}},
            {"vocab_override": {"CARTQ_compl": "CTRL"}},
            {"vocab_override": {"adherence_a": "OBS", "n_psy_ses": "OBS"}}],
    # K12: 假装取到了耐力结局 RCT
    "K12": [{"endurance_outcome_found": True}],
    # K13: 摘要里"多出 CI" / "效应量不足" ⇒ 两个方向都喂
    "K13": [{"cm_abstract_ci_count": 1}, {"cm_abstract_es_count": 0}],
    # K14（依从·剂量核）: OR 塌成 1（工作坊毫无效果）；或饱和点挪到 0（端点无定义）
    "K14": [{"w_or_sat": 1.0}, {"w_d_sat_min": 0.0}],
    # K15（依从·两侧 CI）: 三个已发表区间各自被破一次（⇒ 两侧形状不再成立）
    "K15": [{"adh_cue_ci": (-0.02, 0.07)},   # 对齐提示：CI 现在跨 0（不再"动"）
            {"adh_instr_ci": (0.01, 0.04)},  # 动作指导：CI 现在排除 0（也"动"了）
            {"adh_full_or_ci": (1.00, 17.50)}],  # 全方案 OR：CI 现在跨 1
}

SELFTEST_MUST_FAIL = set(BAD_INPUTS)


def apply_bad_override(override: Dict) -> R.CoachParams:
    """对外入口（= `_apply_with_impl`）：先**复位**实现开关，再装这次覆盖。

    ⚠ ⛔ 不许在自检里直接调 `apply_override` —— 那样实现开关会**跨条泄漏**。
    """
    return _apply_with_impl(override)


def apply_override(base: R.CoachParams, override: Dict) -> R.CoachParams:
    """⛔ 只改**模型输入**；⛔ 不动期望常数（PUB_*）。

    未知键**抛异常**（⛔ 不静默忽略 —— 一个被忽略的喂靶键会让该 fact 假绿）。
    """
    bd = {f: getattr(base.base, f) for f in base.base.__dataclass_fields__}
    rd = {f: getattr(base, f) for f in base.__dataclass_fields__ if f != "base"}
    for k, v in override.items():
        if k in bd:
            bd[k] = v
        elif k in rd:
            rd[k] = v
        elif k == "prescribed_scale":
            # ⭐ K2 的**实现开关**（住在 model_coach.IMPL_KNOBS 里 ⇒ 它改的是真代码路径）
            R.IMPL_KNOBS["prescribed_scale"] = float(v)
            continue
        elif k == "edmcq_nonloading_override":
            # ⭐ K10 的仪器**登记表**覆盖（登记表住在本文件 ⇒ 只改登记，⛔ 不改模型）
            _INSTR_OVERRIDE["EDMCQ_C_n_nonloading"] = int(v)
            continue
        else:
            raise KeyError(f"apply_override: {k!r} 既不是 M.Params 也不是 CoachParams 的字段"
                           f" —— ⛔ 喂靶键不许被静默忽略")
    return R.CoachParams(base=M.Params(**bd), **rd)


# ⭐ K10 的实现开关：仪器登记表的覆盖 —— ⚠ 它的读写口定义在本模块**顶部**
#   （`INSTRUMENTS` 之后），因为 `FACT_ID` 在**加载期**就要跑一遍全部 fact。
#   ⛔ 这里**不再重定义**（重定义会把上面那份覆盖掉，且是一处静默的重复定义）。


# ======================================================================
# ③ NOOP_INPUTS —— 每条事实的**无关扰动**（应当**保持绿**）
# ----------------------------------------------------------------------
# ⚠ 为什么必须**非平凡**：若 no-op 写成 `{}`（空覆盖），它对该事实**恒等**
#   ⇒ 「保持绿」是**恒真**的，什么都没证到。⇒ `control_audit` 会把这条扰动拿去跑
#   **全部**事实，要求 **≥1 条别的**事实的 `sim` 变了（`perturbation_real` + `witness`）。
#     ⭐「无关」= 对**本事实**无关，⛔ 不是对**模型**无关。
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "K1":  [{"rho_hi": 12.0}],        # 监督比 vs 营末 TSB
    "K2":  [{"camp_uplift": 1.25}],   # 营强度 vs 处方量恒等
    "K3":  [{"camp_days": 21}],       # 营期 vs 增益比
    "K4":  [{"camp_uplift": 2.00}],   # 营强度 vs 肌群限制
    "K5":  [{"rho_hi": 15.0}],        # 监督比 vs 报告者偏置
    "K6":  [{"camp_uplift": 1.25}],   # 营强度 vs 解耦
    "K7":  [{"rep_delta_ath": -0.80}],  # 报告者偏置 vs 减量时长
    "K8":  [{"camp_uplift": 1.25}],   # 营强度 vs 标签自洽
    "K9":  [{"rho_hi": 20.0}],        # 监督比 vs 工作坊剂量
    "K10": [{"camp_uplift": 1.25}],   # 营强度 vs 仪器失效项
    "K11": [{"camp_days": 21}],       # 营期 vs 关系簇控制量计数
    "K12": [{"rho_hi": 18.0}],        # 监督比 vs 检索证据
    "K13": [{"camp_uplift": 1.25}],   # 营强度 vs 摘要 CI 计数
    "K14": [{"rho_hi": 19.0}],        # 监督比 vs 依从剂量核
    "K15": [{"camp_uplift": 1.25}],   # 营强度 vs 依从两侧区间
}

RED_STATUSES = ("FAIL", "ERROR", "SKIP")      # 与 run_coach.RED 同一把尺子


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
        # ⭐ 三个条件**同时**成立才算这条事实被自证
        return self.reddened and self.noop_ok and self.perturbation_real


def _run_all(cp: R.CoachParams) -> Dict[str, FactResult]:
    out: Dict[str, FactResult] = {}
    for fn in FACTS:
        try:
            r = fn(cp)
        except Exception as exc:                          # noqa: BLE001
            out[fn.__name__] = FactResult("??", fn.__name__, "-", "-", "ERROR",
                                          f"raised: {exc!r}", "-", "-", "-")
            continue
        out[r.id] = r
    return out


def _safe_run(fid: str, cp: R.CoachParams) -> FactResult:
    fn = FACT_ID[fid]
    try:
        return fn(cp)
    except Exception as exc:                              # noqa: BLE001
        return FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                          f"raised: {exc!r}")


def control_audit(cp: Optional[R.CoachParams] = None) -> List[FactControl]:
    """⭐ 逐条事实跑**双向**负控。返回记录，⛔ 不改任何模型行为。

    方向 1（坏输入 ⇒ 必须红）：每条事实的 `BAD_INPUTS`
    方向 2（无关扰动 ⇒ 必须绿）：每条事实的 `NOOP_INPUTS`
    ⭐ 附加物证（perturbation_real）：把 no-op 扰动拿到**全部**事实下跑一遍，
      要求 ≥1 条**别的**事实的 `sim` 变了 ⇒ 证「保持绿」不是**空喂**换来的恒真。
    """
    cp = cp or R.CoachParams()
    reset_impl_knobs()
    base = _run_all(cp)
    reset_impl_knobs()
    recs: List[FactControl] = []
    for fn in FACTS:
        fid = fn(cp).id
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        st_bad = [_safe_run(fid, _apply_with_impl(ov)).status for ov in bads]
        n_red = sum(1 for s in st_bad if s in RED_STATUSES)
        n_fail = sum(1 for s in st_bad if s == "FAIL")
        n_green = 0
        witnesses: List[str] = []
        for ov in noops:
            r_np = _safe_run(fid, _apply_with_impl(ov))
            if r_np.status == "PASS":
                n_green += 1
            cur = _run_all(_apply_with_impl(ov))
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
            reddened=reddened, noop_ok=(n_green == len(noops) and len(noops) > 0),
            perturbation_real=bool(witnesses), witness=" ".join(witnesses), note=note))
    return recs


def _apply_with_impl(ov: Dict) -> R.CoachParams:
    """把**实现层**的喂靶开关先**复位**再装好，然后应用普通覆盖。

    ⚠ ⭐ 复位那一步是**承重**的：不做它，上一个 fact 的坏实现会**漏到**下一个 fact 上
      ⇒ 出现**假红**（一条被别的喂靶牵连变红的事实，它自己的断言从未被证明会红）。
    """
    reset_impl_knobs()
    return apply_override(R.CoachParams(), ov)
