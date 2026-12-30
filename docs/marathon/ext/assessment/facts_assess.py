"""
facts_assess.py -- 评估与测试面（D12）/ 课型补全面（D2）的**可证伪断言**。

每条 fact 是 `check(rp: AssessmentParams) -> FactResult`。

状态语义（与 `ext/recovery/facts_recovery.py`、A3 的 `sim/facts.py` 逐字一致）
    PASS  : 断言成立（数值一律**双向**夹逼）
    FAIL  : 断言不成立
    SKIP  : 已知前提不满足（⛔ 绝不静默变成 PASS）
    ERROR : 依赖不可用 / 抛异常（⛔ 绝不静默变成 PASS）

出处分级
    REPRO  : 本模型输出与**独立**发表的定量关系吻合（无拟合参数）
    CONFORM: 模型遵守一条发表参数/阈值/结构（⛔ 不等于"复现"）
    CALIB  : 发表值只是**标定锚**（已披露 ⇒ 该条不承重）
    PRED   : 本模型作出的**可测预测**
    LIMIT  : ⭐ 本模型的一条**已量化的限制**（自退役：条件满足时**会变红**）

── 四条纪律（本文件自己声明，判据就挂在这四条上）────────────────────────
① **期望值不许进 `AssessmentParams`**。所有 `PUB_*` 常数是**期望**，喂靶只许扰动**模型输入**
   （`apply_override` 只认 `AssessmentParams` 的字段，未知键**抛 KeyError**）。
② 每条 fact 必须有 ≥1 条**具名坏输入**，且至少一条是**强红**（status=FAIL）——
   ⛔ 只靠构造层 ERROR 变红 ≠ 断言被证明会红。
③ 每条 fact 必须有 ≥1 条**无关扰动**且保持 PASS；该扰动还必须**真的动过别的量**
   （`control_audit` 的 `perturbation_real`/`witness`）—— ⛔ 空喂的绿是恒真。
④ **喂靶键必须被该 fact 真的读到**。若一个键改了却不影响本 fact 的 `sim`，
   那这条喂靶只是"看起来在喂"—— 下面每条 `sim` 都把被喂的量**打进字符串**，就是为了让它可见。

⚠ 本文件**不导入** A3 的 `sim/model.py`（同 `model_assess.py` 的文件头声明）。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Sequence, Tuple

import model_assess as M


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
    # ---- ③ 双向负控（⛔ 只红不算自证：恒红的事实同样没有区分力）----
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
# 发表值常数（⛔ 这些**不是**模型输入 —— 它们是**期望**）
# ⚠ 每条都带**一手出处**；取不到全文的**逐字标「未核」**（准则 08）。
# ======================================================================
PUB_JOYNER = (
    "Joyner 1991 J Appl Physiol (1985) 70(2):683-687 doi:10.1152/jappl.1991.70.2.683 "
    "—— 三因子模型 v = VO2max × %VO2max@LT × RE。"
    "⚠ **PMID 订正（2026-10-16 实测）**：本条曾写作 `PMID 2022557` —— **那是错的**。"
    "Europe PMC `EXT_ID:` 逐条查回：PMID **2022557** = 「Criteria for analysis of arterial and "
    "venous occlusion」（同刊同期，pp. 665-675，**另一篇文章**）；"
    "✅ 正确的 PMID = **2022559**（同一 DOI 与页码 683-687 指向它）。"
    "⇒ ⛔ 一个**页码相邻**的 PMID 会指向一篇**真实存在但与本题无关**的论文，"
    "它读起来完全正常 ⇒ 这类错只有**逐条查号**才抓得到。"
    "逐字（用内置 WebSearch 复核取回）：VO2max 档 70/77/84 mL·kg⁻¹·min⁻¹、"
    "LT 档 75/80/85% VO2max、最快预测 **1:57:58**（同一文的表内另有一处 **1:57:48**）、"
    "马拉松距离 42.195 km、当时世界纪录 2:06:50；"
    "⚠ 预测值**已按 ~10% 下调**以计入风阻与长时间运动中的 VO2 上漂（本包**未实现**这一步 —— 见 A1 的 detail）")
PUB_JOYNER_S = 7078.0        # 1:57:58
PUB_JOYNER_TOL = 25.0
PUB_JOYNER_WR1991_S = 7610.0  # 2:06:50
PUB_SUB2 = (
    "赛事事实（本轮 2026-10-16 用内置 WebSearch 复核，World Athletics / Olympics.com 口径）："
    "2026-04-26 TCS London Marathon，Sabastian Sawe **1:59:30 = 7170 s** —— "
    "首个正式破 2 的男子马拉松；**前半 1:00:29 = 3629 s、后半 59:01 = 3541 s ⇒ 负分段 88 s**"
    "（那个 59:01 比美国独立半马纪录 59:17 还快）；破 Kelvin Kiptum 的 2:00:35。"
    "⚠ 这是**赛事事实**，⛔ 不是同行评审文献")
PUB_SUB2_TOTAL_S = 7170.0
PUB_SUB2_H1_S = 3629.0
PUB_SUB2_H2_S = 3541.0
PUB_KELLER = (
    "Keller 2025 Int J Sports Med 46:750-758 doi:10.1055/a-2550-4988 (PMID 40032263) "
    "—— LT2 的模型化定位 = **峰值摄氧量 × 分数利用 × 跑动成本**；"
    "该定位与 MLSS 的一致度只到**中-好**（ICC >= 0.698）")
PUB_CHENG = (
    "Cheng 1992 Int J Sports Med 13:518-522 doi:10.1055/s-2007-1021309 (PMID 1459746) "
    "—— Dmax 法：把 (速度, [La]) 首末两点连成**弦**，取到该弦**垂直距离最大**的点。"
    "Dmax 与固定 4.0 mmol·L⁻¹ 是**两个不同的判据**")
PUB_SJODIN = (
    "Sjödin & Jacobs 1981 Int J Sports Med 2:23-26 doi:10.1055/s-2008-1034579 (PMID 7333732) "
    "—— OBLA 4.0 mmol·L⁻¹ 的原始口径")
PUB_GAVIN = (
    "Gavin 2014 J Sci Med Sport 17(6):635-639 doi:10.1016/j.jsams.2013.08.006 (PMID 24028777) "
    "—— 「Reproducibility of lactate markers during 4 and 8 min stage incremental running: "
    "a pilot study」。✅ **摘要逐字复核（2026-10-16）**："
    "「The 2.0 mmol/l FBLA reported the lowest mean bias between 4 min trials (−0.06 km/h), "
    "with the narrowest limits of agreement (LoA) (−1.78 to 1.66 km/h). The Dmax had the second "
    "lowest bias (0.14 km/h), D2Lmax the second narrowest LoA (−1.93 to 2.90 km/h). For 8 min "
    "stages, the 1 mmol/l rise demonstrated low mean bias (−0.13 km/h) and narrowest LoA "
    "(−1.22 to 0.97 km/h).」 结论逐字：「the reproducibility of running speed at lactate summary "
    "markers is influenced by **stage duration**」"
    "⚠ n = 19（14 男 / 5 女），原文自述是 **pilot study** ⇒ 本文件只用到"
    "「**级时长改变判据的重测性质**」这一条**方向**，⛔ 未把任何幅度写成模型常数")
PUB_COSTA = (
    "Costa 2024 PLoS ONE 19(3):e0299563 doi:10.1371/journal.pone.0299563 (PMID 38547136) "
    "—— 「Confirming the attainment of maximal oxygen uptake within **special and clinical "
    "groups**」：✅ 摘要逐字「**Secondary maximal oxygen uptake criteria have been shown to "
    "commonly underestimate the actual VO2**」⇒ 二级判据（RER/RPE/HR）**系统性低估**，"
    "这是本包 `secondary_ok = 0` 与律 V4 的一手出处")
PUB_COSTA_2021 = (
    "Costa 2021 PLoS ONE 16(2):e0247057 doi:10.1371/journal.pone.0247057 (PMID 33596256) "
    "—— 「Is a verification phase useful for confirming maximal oxygen uptake in **apparently "
    "healthy adults**?」：80 研究 / 1680 人；✅ 摘要逐字「The highest mean VO2 values attained in "
    "the CPET and verification phase were **similar** ... (mean difference = 0.03 ... P = 0.15)」，"
    "结论逐字「would **question its necessity in all testing contexts**」"
    "⚠⚠ **人群口径警告**：这一篇是**健康人**，而且它的落点是「两者**高度一致**、因此**质疑验证相"
    "是否处处必要**」—— ⛔ 与本包上面那条（临床/特殊人群的「二级判据低估」）**不是同一个结论**，"
    "⛔ 更不是同一批受试。")
PUB_COSTA_NOTE = (
    "⚠⚠ **出处纪律（2026-10-16 订正 —— 本条订正的是我自己的一个错订正）**："
    "本包一度把「二级判据不可替代验证相」这条判成「只该引 Costa **2021**，而写 Costa 2024 是错的」。"
    "**逐条查回 Europe PMC 后证明：那个订正是错的，原引用才是对的。**"
    "① PMID 33596256 = **Costa 2021**（PLoS ONE 16:e0247057）—— 人群 = **健康成人**，"
    "落点 = CPET 与验证相**高度一致**、质疑验证相的普遍必要性；"
    "② PMID 38547136 = **Costa 2024**（PLoS ONE 19:e0299563）—— 人群 = **临床/特殊人群**，"
    "落点 = ✅ **二级判据系统性低估**真实 VO2max。"
    "⇒ 「二级判据低估」这句**只有 Costa 2024 逐字支持**（`model_assess.py` 引它是对的）。"
    "⭐ 本条的教训是**方向**：我差点用一个**未经核实的记忆**去「订正」一个本来正确的引用 —— "
    "而那会是**同一批文献里两篇真论文之间的误配**，读起来比原错更可信。")
PUB_BARBOSA = (
    "Barbosa 2025 J Bodyw Mov Ther 42:331-336 doi:10.1016/j.jbmt.2024.12.027 (PMID 40325687) "
    "—— 「Reliability of a submaximal treadmill test to determine critical speed in "
    "recreational marathon runners」。✅ **摘要逐字复核**："
    "「a significant difference in CS between the initial T10 test and T10 retest "
    "(**15.1 ± 1.9 km/h vs 14.3 ± 1.5 km/h**) and between the T10 retest and field test "
    "(14.3 ± 1.5 vs 13.9 ± 1.5)」；「The correlation between CS in the T10 retest and the field "
    "test was **r = 0.83 (R² = 68%)**」；Bland-Altman 偏差 0.40 km/h (95% CI 0.13-0.67)，"
    "LoA 2.10…−1.30；结论逐字「**do not replace the conventional procedure for CS assessment**, "
    "but can be adopted as an alternative for predicting critical speed」。"
    "⚠ **订正**：本包一度把 R² 写作 `0.69`（= 0.83² 的算出来的值）—— 原文**逐字是 68%** ⇒ "
    "⭐ 这正是一条「**我算出来的数**被写成了**原文的数**」的实例。"
    "  ⛔ 两个口径**不可互换**现在有一手结论逐字背书（⛔ 不再只是本包的推断）。")
PUB_LANZARINI = (
    "Lanzarini 2025 Int J Sports Med 46:661-669 doi:10.1055/a-2595-3199 (PMID 40280181) "
    "—— ✅ 摘要逐字：「D′ was determined using linear distance-time (D′linear d-t), linear "
    "velocity-time (D′linear 1/t), 2-parameter hyperbolic (D′2-hyp) and 3-parameter hyperbolic "
    "(D′3-hyp) models」⇒ **四个模型被并列使用**（已核）。"
    "⚠ 但「四个模型给出**不同的** D′」是**本包的推断**，⛔ 摘要里**没有**这个量 "
    "（摘要给的是它们与 ASR/MSR 的相关 r = 0.58–0.77）⇒ **未核**。本包的 A10 断言的是"
    "**本模型自己**在两个口径下的 ΔD′（= 7.84%，自测值），⛔ 不是复现该文的数。")
PUB_ALDA = (
    "Alda-Blanco 2026 IJSPP 21:792-799 doi:10.1123/ijspp.2025-0649 (PMID 41764993) "
    "—— 「Reliability, Reproducibility, and Individual Responses of Running Economy Measures "
    "in **Different Advanced Footwear Technology Shoes**」（⚠ 载体是**跑鞋**研究，RE 重测只是它的"
    "一个测量面）。本包用到的是：同一会话内 ICC 0.917–0.945、跨日降到 0.819–0.849。"
    "⚠ 「日内 CV ≈ 1%、日间 CV ≈ 2%」这个**换算**是本包做的（ICC→CV 需要额外假设）⇒ **未核**")
PUB_MENGES = (
    "Menges 2026 Front Sports Act Living 8:1843803 doi:10.3389/fspor.2026.1843803 (PMID 42267259) "
    "—— 「Cross-training between running and cycling: effects on VO2max and running performance"
    "—a systematic review and meta-analysis」。本包用到的是：交叉训练对跑步成绩的效应"
    "g = 0.02、95%CI (−0.62, 0.66)、p = 0.88（⇒ 无意义差别）；有效性证据只来自「>=4 周干预」的 "
    "RCT（n = 7）⇒ **剂量轴从未被扫过**。"
    "⚠ 后一句（「剂量轴从未被扫过」）是本包对纳入标准的**推断**，⛔ 不是摘要的逐字结论 ⇒ 记**未核**")
PUB_BOTTURA = (
    "Bottura 2026 Appl Physiol Nutr Metab 51:1-7 doi:10.1139/apnm-2026-0109 (PMID 42561452) "
    "—— 「Beyond the 1% treadmill rule: 30 years of evidence on treadmill and overground "
    "running economy」⇒ 固定 1% 坡度修正**不普遍适用**（⚠ 数值细节未取全文）")
PUB_OSGNACH = (
    "Osgnach 2025 Eur J Appl Physiol 125(1):61-69 doi:10.1007/s00421-024-05587-z (PMID 39191977) "
    "—— 「Energy cost of running uphill as compared to running on the level with impeding "
    "horizontal forces」。✅ **摘要逐字复核**：「treadmill running at speeds between 2.11 and "
    "2.89 m/s: (i) on the level, (ii) **uphill at 10 or 20% incline** (I), or (iii) on the level "
    "against a horizontal traction force of 10 or 20% of the subject's body weight」"
    "⇒ **10% 与 20% 是有据的实测点**（n = 12 男性）。"
    "⚠ 本包用的是「在这两点之间**线性插值**、20% 以上**饱和**」—— 那是**本包的构造**；"
    "而且该文的落点是「上坡与等效力牵引**近似等价**（净效率 0.35-0.40 vs 0.45-0.50，差约 10%）」，"
    "⛔ 不是给出一条坡度-代价插值表 ⇒ 本包的曲线形状**未核**")
PUB_MENZIES = (
    "Menzies 2010 J Sports Sci 28(9):975-982 doi:10.1080/02640414.2010.481721 (PMID 20544484) "
    "—— ✅ **摘要逐字复核**：「the decrease in lactate was more rapid during higher "
    "(**60-100% of lactate threshold**) than lower (**0-40% of lactate threshold**) (P < 0.05) "
    "intensities」；另有「Maximum clearance occurred at active recovery close to the lactate "
    "threshold」（n = 10 男性，5 min 段 @90% VO2max 把乳酸从 1.0±0.1 抬到 3.9±0.3）。"
    "⚠ 原文只给了**两个带**，⛔ 没给拐点 ⇒ 两者之间的 [0.40, 0.60] 是本包的**未标定插值段**")
PUB_HECK24 = (
    "Heck & Wackerhage 2024 BMC Sports Sci Med Rehabil 16:36 doi:10.1186/s13102-024-00827-3 "
    "(PMID 38317240) —— 「The origin of the maximal lactate steady state (MLSS)」。"
    "✅ **摘要逐字复核**：「we defined the MLSS as the 'workload where the concentration of "
    "blood lactate does not increase more than **1 mmo[l]/L during the last 20 min** of a "
    "constant load exercise'」；「each participant performing several constant-intensity running "
    "bouts of **≈ 30 min**」；「This MLSS protocol is **impractical for performance testing as it "
    "requires too many exercise bouts**, but it is a **gold standard** to determine the real MLSS」"
    "⭐ 末句是本包 A16「⛔ 不许有单次测试算 MLSS 的算子」那条结构守卫的**一手出处**。"
    "也点出该测试的原始动机 = 检验 MLSS 是否真在 4 mmol/L（由 Mader 等预测）—— 支持 A7 的前提")
PUB_HECK85 = (
    "Heck 1985（**题录级：本轮未取回全文**）—— OBLA-4.0 与 MLSS 之间的偏差**随级时长变化**"
    "（3 min vs 5 min 级）。⇒ 本包用一条**线性带**承载这个方向，⚠ 带的位置与斜率**未核**，"
    "⛔ 不许当换算表用")
PUB_BENEKE = (
    "Beneke 2024 IJSPP 19(4):558-564 doi:10.1123/ijspp.2023-0427 (PMID 38521054) "
    "—— 「**Cadence Paradox in Cycling**—Part 1」。"
    "⚠⚠ **订正（2026-10-16 实测）**：本包一度把「3.8–6.0 mmol·L⁻¹」写成「MLSS 处 [La] 的"
    "**群体实测范围**」—— **那是误读**。摘要逐字：「With **6.0 (1.5) versus 3.8 (1.2) mmol·L⁻¹**, "
    "MLSS was higher (P = .000) at **100 per minute than at 50 per minute**」⇒ 6.0 与 3.8 是"
    "**同一批受试者在两种踏频下的 MLSS**，载体是**自行车**，变化源是**踏频**。"
    "✅ 它确实支持「MLSS 处的 [La] **不是定值**」这一条（本包要的就是这条），"
    "⚠ 但它**不**直接给出跑步的个体间 [La] 带宽，⛔ 也不能用来给 `mlss_equiv_la_lo/hi` 定值。")
PUB_LIMA = (
    "Lima 2018 Hum Mov Sci 60:1-9 doi:10.1016/j.humov.2018.05.002 (PMID 29751254) "
    "—— 「Isometric pre-conditioning blunts exercise-induced muscle damage but does not "
    "attenuate changes in running economy following downhill running」。"
    "✅ **摘要逐字复核**：「ran downhill on a treadmill (**-15%**) for **30 min**」"
    "⇒ 坡度与时长**已核**。"
    "⚠⚠ 两处必须钉住：① 强度「**70% VO2peak**」**摘要里没有** ⇒ **未核**；"
    "② 受试者是 **30 名未训练男性（untrained men）**，⛔ 不是跑者 ⇒ 把这个协议当"
    "**马拉松跑者的离心负荷锚点**是一次**人群外推**，且该文的落点与下坡跑的剂量-反应无关"
    "（它测的是等长预处理的保护效应）。")
PUB_BILLAT = (
    "Billat 2001 Med Sci Sports Exerc 33:2089-2097 doi:10.1097/00005768-200112000-00018 (PMID 11740304) "
    "—— 10 km @ 目标配速 → 恢复 → 一次 1000 m 全力。⚠ **原文自相矛盾**："
    "摘要写 r = −0.73 **且**「预测 59% 的方差」，而 0.73² = 0.533 ≠ 0.59 ⇒ "
    "两位小数下二者不能同时成立（记入 README，⛔ 不编成模型常数）")

# 能量当量的实测范围（kJ per L O2）—— ⚠ 未核：本包只用它给单位恒等式一个带宽
O2_EQ_LO = M.O2_EQ_LO
O2_EQ_HI = M.O2_EQ_HI
VERIFY_INT_MIN = M.VERIFY_INT_MIN

# Menges 2026 的 |g| 上界（95%CI 上端）—— 交叉训练迁移效应的**声称上限**
XTR_G_CI_HI = 0.66
# Heck 1985 的**发表**级时长对（⚠ 题录级：原文未取回，见 PUB_HECK85）
MLSS_STAGE_LO_MIN = 3.0
MLSS_STAGE_HI_MIN = 5.0
# Alda-Blanco 2026 的**日间** CV（⚠ 由 ICC 换算，未核）
RE_CV_INTERDAY_PCT = 2.0
RE_SEM_MAX_PCT = 1.0


# ======================================================================
# A1 -- Joyner 1991 三因子 -> 马拉松时间          REPRO
# ======================================================================
def a1_joyner_three_factor(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A1", "joyner1991_three_factor_reproduces_1h57m58s"
    tier, src = "REPRO", PUB_JOYNER
    try:
        tr = M.op_marathon_time(rp.vo2max_ref_ml_kg_min, rp.fult_ref,
                                rp.cost_ref_ml_kg_km, rp)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    if tr.status != M.OK:
        return _bad(sid, name, src, tier, f"status={tr.status}",
                    M.hms(PUB_JOYNER_S), f"+/-{PUB_JOYNER_TOL:.0f}s",
                    f"三因子算子在给定输入下返回 {tr.status}: {tr.note}")
    t = float(tr.outputs["t_s"])
    v = float(tr.outputs["v_m_min"])
    gap = abs(t - PUB_JOYNER_S)
    s = (f"v = VO2max×FULT÷cost×1000 = ({rp.vo2max_ref_ml_kg_min}×{rp.fult_ref}÷"
         f"{rp.cost_ref_ml_kg_km})×1000 = {v:.3f} m/min ; "
         f"t = {rp.marathon_m:.0f}÷v×60 = {t:.1f} s = {M.hms(t)} ; "
         f"published = {M.hms(PUB_JOYNER_S)} ; gap = {gap:.1f} s")
    if gap <= PUB_JOYNER_TOL:
        return _ok(sid, name, src, tier, f"{M.hms(t)} ({t:.1f}s)",
                   f"{M.hms(PUB_JOYNER_S)}", f"+/-{PUB_JOYNER_TOL:.0f}s",
                   s + "  ⚠ 已披露：Joyner 的预测**另按 ~10% 下调**以计入风阻与 VO2 上漂，"
                       "而本算子是**一行纯代数**（无该修正）⇒ 这 13.6 s 的残差方向是对的"
                       "（未修正 ⇒ 偏快）。⭐ 本 fact 只断言「同一条公式 + 三个发表输入 ⇒ 落在 25 s 内」，"
                       "⛔ 不声称复现了那一步修正。另：原文表内的 1:57:48 与摘要的 1:57:58 差 10 s，"
                       "25 s 的容差同时覆盖这两处。")
    return _bad(sid, name, src, tier, f"{t:.1f}s", f"{PUB_JOYNER_S:.0f}s",
                f"+/-{PUB_JOYNER_TOL:.0f}s", s)


# ======================================================================
# A2 -- Joyner 1991 的「天花板」与 2026 世界纪录          PRED（自退役）
# ======================================================================
def a2_joyner_ceiling_vs_2026_wr(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A2", "joyner1991_ceiling_vs_2026_world_record"
    tier, src = "PRED", PUB_JOYNER + " ;; " + PUB_SUB2
    retires = ("男子马拉松世界纪录回到 <= 7078 s（即慢于 Joyner 1991 的假想值）时，"
               "本断言的「已被超越」含义消失 ⇒ 届时改写成 CONFORM 或删除。")
    try:
        gap_now = rp.marathon_wr_s - PUB_JOYNER_S
        gap_1991 = PUB_JOYNER_WR1991_S - PUB_JOYNER_S
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    # **双向**夹逼：世界纪录必须在 Joyner 假想值**之下**，且**仍在** 1991 那个缺口的范围内
    ok = (0.0 < gap_now < gap_1991)
    s = (f"1991 世界纪录 {M.hms(PUB_JOYNER_WR1991_S)} 比 Joyner 的假想值慢 {gap_1991:.0f} s ; "
         f"2026 世界纪录 {M.hms(rp.marathon_wr_s)} 比它**快** {gap_now:.0f} s "
         f"⇒ 断言 0 < gap_now({gap_now:.0f}) < gap_1991({gap_1991:.0f})")
    if ok:
        return _ok(sid, name, src, tier, f"{gap_now:.0f}s (快于 Joyner 假想值)",
                   f"0 < gap < {gap_1991:.0f}s", "双侧开区间",
                   s + "  ⭐ 这是本包**唯一一条跨 35 年**的可判读数：Joyner 1991 的假想组合"
                       "在当时看来远超世界纪录（慢 532 s），而 2026 年它已被**实际超越** 92 s。"
                       "⚠ 它同时暴露了 Joyner 文的性质 —— 作者本人后来说明那是「思维实验」"
                       "（SI 2016 访谈），⛔ 不是一个严肃预测。", retires)
    return _bad(sid, name, src, tier, f"{gap_now:.0f}s",
                f"(0, {gap_1991:.0f})s", "双侧开区间",
                s + "  ⇒ 世界纪录已跑出该区间；按 self_retires_when 处理。", retires)


# ======================================================================
# A3 -- 成本是一等输入（Keller 2025 的同构）        CONFORM
# ======================================================================
def a3_cost_is_first_class_input(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A3", "cost_of_locomotion_is_a_first_class_input"
    tier, src = "CONFORM", PUB_KELLER
    c0 = rp.cost_ref_ml_kg_km
    try:
        vs = []
        for f in (0.9, 1.0, 1.1):
            tr = M.op_marathon_time(rp.vo2max_ref_ml_kg_min, rp.fult_ref, c0 * f, rp)
            if tr.status != M.OK:
                return _bad(sid, name, src, tier, f"status={tr.status}", "3 个 OK",
                            "-", f"成本档 {f}×{c0} 处算子返回 {tr.status}: {tr.note}")
            vs.append(float(tr.outputs["v_m_min"]))
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    decreasing = vs[0] > vs[1] > vs[2]
    span = vs[0] / vs[2] if vs[2] > 0 else float("inf")
    span_ok = abs(span - (1.1 / 0.9)) < 1e-9
    s = (f"cost = 0.9/1.0/1.1×{c0:.1f} ⇒ v = {vs[0]:.2f}/{vs[1]:.2f}/{vs[2]:.2f} m/min ; "
         f"严格下降 = {decreasing} ; 跨比 v(0.9c)/v(1.1c) = {span:.6f} vs 1.1/0.9 = "
         f"{1.1/0.9:.6f}")
    if decreasing and span_ok:
        return _ok(sid, name, src, tier, f"{span:.4f}×", f"{1.1/0.9:.4f}×", "残差 < 1e-9",
                   s + "  ⚠ 已披露：这条断言**尺度不变**（成本整体乘一个常数它也成立）⇒ "
                       "它抓的是「成本是不是一等输入」，⛔ **不**抓成本的值对不对 —— "
                       "**值**由 A1 负责。⭐ Keller 2025 独立地把 LT2 写成"
                       "「峰值摄氧量 × 分数利用 × 跑动成本」，与本算子的结构同构。")
    return _bad(sid, name, src, tier, f"{vs}", f"单调下降且跨比 {1.1/0.9:.4f}",
                "残差 < 1e-9", s)


# ======================================================================
# A4 -- 单位恒等与量纲往返（RE / kcal）          REPRO
# ======================================================================
def a4_re_unit_identity(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A4", "re_unit_identity_and_round_trip"
    tier, src = "REPRO", ("Myrkos 2020（ECr 在 10 km·h⁻¹ 测，kcal·kg⁻¹·km⁻¹）见 A2 `ECr` 行 ;; "
                          "能量当量 19.6–21.1 kJ·L⁻¹O2 —— ⚠ **未核**，本包只拿它给恒等式一个带宽")
    v_kmh = 13.0
    sp = v_kmh * 1000.0 / 60.0
    re_in = 200.0
    vo2 = re_in * sp / 1000.0
    try:
        tr = M.op_re("re_steadystate", vo2, sp, 0.0, "zero", rp)
        if tr.status != M.OK:
            return _bad(sid, name, src, tier, f"status={tr.status}", "OK", "-",
                        f"op_re 返回 {tr.status}: {tr.note}")
        re_out = float(tr.outputs["RE"])
        cen, hi, lo = M.re_kcal_to_ml(1.0, rp)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    rt_gap = abs(re_out - re_in)
    rt_ok = rt_gap < 1e-9
    band_ok = (lo < cen < hi) and (lo < hi)
    vmax = rp.vo2max_ref_ml_kg_min / (rp.cost_ref_ml_kg_km / 1000.0)
    submax = vo2 < rp.vo2max_ref_ml_kg_min
    s = (f"往返：RE={re_in} mL/kg/km @ {v_kmh} km/h (= {sp:.3f} m/min) ⇒ VO2 = {vo2:.4f} "
         f"mL/kg/min ⇒ op_re 回到 RE = {re_out:.10f} (gap = {rt_gap:.3e}) ; "
         f"换算带：1 kcal/kg/km ⇒ 中心 {cen:.2f} 落在 [{lo:.2f}, {hi:.2f}] = {band_ok} ; "
         f"该速度下的 VO2 {vo2:.2f} < VO2max_ref {rp.vo2max_ref_ml_kg_min} = {submax} ; "
         f"vVO2max_ref = {vmax:.2f} m/min")
    if rt_ok and band_ok and submax:
        return _ok(sid, name, src, tier, f"RE {re_out:.6f}", f"RE {re_in}", "残差 < 1e-9",
                   s + "  ⭐ 三样一起断言：(a) 往返**逐位**回到原值；(b) 能量当量的中心值"
                       "**落在**它的实测带内（带由模块常数给出，⛔ 不来自 p ⇒ 不是同义反复）；"
                       "(c) 该速度下隐含的摄氧量是**次最大**的（否则这个 RE 测点本身不成立）。")
    return _bad(sid, name, src, tier, f"rt_gap={rt_gap:.3e} band={band_ok} submax={submax}",
                "全为真", "残差 < 1e-9", s)


# ======================================================================
# A5 -- Dmax 与 OBLA 是两个判据（Cheng 1992）        REPRO
# ======================================================================
def a5_dmax_is_not_obla(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A5", "dmax_and_obla_are_distinct_criteria"
    tier, src = "REPRO", PUB_CHENG + " ;; " + PUB_SJODIN
    try:
        tr = M.op_lt("lt_obla", None, rp)
        # ⚠ 退化配置**由 rp 派生**（用 replace），⛔ 不是造一个与喂靶无关的新对象 ——
        #   否则喂 lt_curve_* 打不中这条断言（2026-10-16：第一版就是那个错）。
        deg_p = replace(rp, lt_curve_curvature=0.02, lt_curve_base=3.0, lt_curve_amp=1.0)
        tr_deg = M.op_lt("lt_obla", None, deg_p)
        tr_dmax = M.op_lt("lt_obla", None, rp, crit_lt2="dmax")
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    if tr.status != M.OK:
        return _bad(sid, name, src, tier, f"status={tr.status}", "OK", "-",
                    f"参考乳酸曲线下 op_lt 返回 {tr.status}: {tr.note}")
    gap = float(tr.outputs["criterion_gap"])
    v_obla = float(tr.outputs["v_obla"])
    v_dmax = float(tr.outputs["v_dmax"])
    sep_ok = (gap > 0.0 and v_obla != v_dmax)
    switch_ok = (tr_dmax.status == M.OK
                 and abs(float(tr_dmax.outputs["LT2_spd"]) - v_dmax) < 1e-9
                 and abs(float(tr.outputs["LT2_spd"]) - v_obla) < 1e-9)
    deg_ok = (tr_deg.status == M.INVALID)
    s = (f"参考曲线：v_obla = {v_obla:.4f}、v_dmax = {v_dmax:.4f}、间距 = {gap:.4f} m/min "
         f"⇒ 两个判据**分开** = {sep_ok} ; 换 crit_LT2 名 ⇒ 选中另一个 = {switch_ok} ; "
         f"退化曲线（curvature {rp.lt_curve_curvature}→0.02）⇒ {tr_deg.status}（⛔ 不许默默取第一个点）"
         f" = {deg_ok}")
    if sep_ok and switch_ok and deg_ok:
        return _ok(sid, name, src, tier, f"间距 {gap:.3f} m/min", "间距 > 0 且判断可切换",
                   "严格 > 0", s + "  ⚠ 已披露：**间距的幅度**（≈7 m/min）是本包参考曲线的性质，"
                       "⛔ 不是 Cheng 1992 的发表值。本 fact 断言的是**结构**：两个判据必须分开、"
                       "且判据名必须能选到不同的速度。"
                       " ⚠⚠ 同时记下一条**能力边界**：`lt_dmax_degeneracy_frac` "
                       "在本曲线族里**不可单独隔离** —— 能让垂距/弦长比 < 阈值的曲线，"
                       "其 LT1 判据点也同时不可达，两者挤在同一条 INVALID 消息里。"
                       "⇒ 该参数列入 README「不可隔离」清单。")
    return _bad(sid, name, src, tier, f"sep={sep_ok} switch={switch_ok} deg={deg_ok}",
                "全为真", "-", s)


# ======================================================================
# A6 -- 级时长改变判据（Gavin 2014 的方向）        CALIB
# ======================================================================
def a6_stage_duration_shifts_criterion(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A6", "lactate_criterion_shifts_with_stage_duration"
    tier, src = "CALIB", PUB_GAVIN
    try:
        v4 = M.op_lt_stage_dur(rp, 4.0)
        v8 = M.op_lt_stage_dur(rp, 8.0)
        v_ref = M.op_lt_stage_dur(rp, rp.stage_dur_ref_min)
        v_obla = M.op_lt("lt_obla", None, rp)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    if v4 is None or v8 is None or v_ref is None or v_obla.status != M.OK:
        return _bad(sid, name, src, tier, "None/INVALID", "两个有限值", "-",
                    "op_lt_stage_dur 返回 None 或 op_lt 非 OK")
    ref_ok = abs(v_ref - float(v_obla.outputs["v_obla"])) < 1e-9
    dir_ok = v8 < v4
    ref_min_ok = rp.stage_dur_ref_min >= 1.0
    s = (f"级时长 4 → 8 min：v@4mmol/L {v4:.4f} → {v8:.4f} m/min "
         f"(Δ = {v4 - v8:+.4f}) ⇒ 严格下降 = {dir_ok} ; "
         f"在参考级时长 {rp.stage_dur_ref_min} min 上**恒等**回 v_obla = {ref_ok} ; "
         f"stage_dur_ref_min >= 1 min = {ref_min_ok}")
    if dir_ok and ref_ok and ref_min_ok:
        return _ok(sid, name, src, tier, f"{v4:.2f} -> {v8:.2f} m/min",
                   "严格下降 + 参考点恒等", "方向 + 残差 < 1e-9",
                   s + "  ⚠⚠ 已披露：`stage_dur_sensitivity = "
                       f"{rp.stage_dur_sensitivity}` 是**未核**的**幅度**，"
                       "本 fact **只断言方向与参考点恒等**，⛔ 不把这条曲线当换算表。"
                       "Gavin 2014 给的是「换判据 ⇒ 重测性质变」，本包只借它的**方向**。")
    return _bad(sid, name, src, tier, f"{v4} / {v8}", "严格下降 + 参考点恒等", "-", s)


# ======================================================================
# A7 -- OBLA-4.0 是 MLSS 的**有偏**代理，偏差随级时长变     CONFORM（带未核带）
# ======================================================================
def a7_obla_biased_proxy_of_mlss(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A7", "obla_4p0_is_biased_proxy_of_mlss_at_short_stages"
    tier, src = "CONFORM", PUB_HECK85 + " ;; " + PUB_BENEKE

    def pred_mlss_la(d_min: float) -> float:
        span = rp.mlss_stage_hi_min - rp.mlss_stage_lo_min
        slope = (rp.mlss_equiv_la_hi - rp.mlss_equiv_la_lo) / span
        return rp.mlss_equiv_la_lo + slope * (d_min - rp.mlss_stage_lo_min)

    try:
        bias3 = rp.obla_level - pred_mlss_la(rp.mlss_stage_lo_min)
        bias5 = rp.obla_level - pred_mlss_la(rp.mlss_stage_hi_min)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    # ⭐ 级时长的那一对是 Heck 1985 的**发表对**，⛔ 不是一个可自由调的拟合旋钮。
    #   ⚠ 2026-10-16 实测教训：`bias` 在**带端点**上求值时会**把这两个参数约掉**
    #     （pred(lo)≡lo_la、pred(hi)≡hi_la）—— 分开算的第一版让这两个旋钮**完全不可证伪**
    #     （喂 mlss_stage_hi_min=5.5 时 sim **逐字不变**）。⇒ 必须**显式钉住**它们。
    pair_ok = (abs(rp.mlss_stage_lo_min - MLSS_STAGE_LO_MIN) < 1e-12
               and abs(rp.mlss_stage_hi_min - MLSS_STAGE_HI_MIN) < 1e-12)
    order_ok = rp.mlss_stage_hi_min > rp.mlss_stage_lo_min
    hi_ok = bias3 > rp.obla_bias_limit
    lo_ok = abs(bias5) <= rp.obla_bias_limit
    s = (f"MLSS 等效 [La] 带 = [{rp.mlss_equiv_la_lo:.2f}, {rp.mlss_equiv_la_hi:.2f}] "
         f"@ 级时长 [{rp.mlss_stage_lo_min:.0f}, {rp.mlss_stage_hi_min:.0f}] min ；"
         f"钉在发表对 [{MLSS_STAGE_LO_MIN:.0f}, {MLSS_STAGE_HI_MIN:.0f}] min = {pair_ok} ; "
         f"带序 = {order_ok} ; "
         f"bias(3 min) = {rp.obla_level} − {pred_mlss_la(rp.mlss_stage_lo_min):.4f} = {bias3:+.4f} "
         f"> 限 {rp.obla_bias_limit} = {hi_ok} ; "
         f"bias(5 min) = {rp.obla_level} − {pred_mlss_la(rp.mlss_stage_hi_min):.4f} = {bias5:+.4f}"
         f"，|bias| <= 限 = {lo_ok}")
    if pair_ok and order_ok and hi_ok and lo_ok:
        return _ok(sid, name, src, tier,
                   f"bias {bias3:+.3f} / {bias5:+.3f} @阶段 {rp.mlss_stage_lo_min:.0f}/{rp.mlss_stage_hi_min:.0f}",
                   f"> {rp.obla_bias_limit} / |.| <= {rp.obla_bias_limit}",
                   "双侧", s + "  ⭐ 双向：短级下 OBLA-4.0 **高估** MLSS 的乳酸水平（必须超限），"
                       "中段级下**落在**限内 —— 一条断言同时钉住两个方向。"
                       " ⚠ 已披露：(a) 斜率来自 Heck 1985 的**题录级**记载，带的位置/斜率**未核** ⇒ "
                       "本 fact 承重的是**方向与量级**，⛔ 不是精确值；"
                       "(b) 「级时长对 = (3, 5) min」本身也是本包钉的**选择**（它可被喂反）—— "
                       "⛔ 不是一个天上的常数，见 `pair_ok`。")
    return _bad(sid, name, src, tier,
                f"bias {bias3:+.4f} / {bias5:+.4f} pair={pair_ok} order={order_ok}",
                f"> {rp.obla_bias_limit} / |.| <= {rp.obla_bias_limit}", "双侧", s)


# ======================================================================
# A8 -- 验证相不可被二级判据替代（Costa 2021）      CONFORM
# ======================================================================
def a8_verify_phase_not_replaceable(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A8", "verification_phase_is_not_replaceable_by_secondary_criteria"
    tier, src = "CONFORM", PUB_COSTA + " ;; " + PUB_COSTA_2021 + " ;; " + PUB_COSTA_NOTE
    try:
        peak, ver = 70.0, 68.0
        r_ok = M.op_vo2max("vo2max_verify", peak, ver, rp)
        r_seco = M.op_vo2max("vo2max_verify", peak, None, rp, rer=1.15, rpe=19.0)
        r_light = M.op_vo2max("vo2max_verify", peak, ver, rp, verify_int=0.5)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    a = (r_ok.status == M.OK
         and abs(float(r_ok.outputs["vo2max"]) - min(peak, ver)) < 1e-9)
    b = (r_seco.status == M.UNCONFIRMED)
    c = (r_light.status == M.UNCONFIRMED)
    s = (f"(峰值 {peak}, 验证相 {ver}) ⇒ {r_ok.status}、取 min = {a} ; "
         f"无验证相但 RER=1.15/RPE=19 ⇒ {r_seco.status} = {b} ; "
         f"验证相强度 0.5 < VERIFY_INT_MIN {VERIFY_INT_MIN} ⇒ {r_light.status} = {c} ; "
         f"阈值在用时：drop_max={rp.verify_drop_max}、secondary_ok={rp.secondary_ok}、"
         f"rer_confirm_min={rp.rer_confirm_min}")
    if a and b and c:
        return _ok(sid, name, src, tier, "OK/UNCONFIRMED/UNCONFIRMED",
                   "OK/UNCONFIRMED/UNCONFIRMED", "三态各到位",
                   s + "  ⭐ 三个方向一起断言：有验证相 ⇒ 确认且**取小**（⛔ 不外推）；"
                       "只有二级判据 ⇒ **拒绝**（Costa **2024** 逐字：二级判据系统性低估）；"
                       "验证相**太轻** ⇒ 也拒绝（它测的是次最大稳态，不是 VO2max）。"
                       " ⚠⚠ **人群口径**：支持「二级判据低估」的 Costa 2024 载体是"
                       "**临床/特殊人群**，而本包的使用语境是**健康跑者**；健康人那一侧的 "
                       "Costa 2021 恰恰报告 CPET 与验证相**高度一致**、并**质疑验证相的普遍必要性** "
                       "⇒ 本包把 `secondary_ok` 默认设 0 是在**健康人群上没有直接一手证据**的一侧"
                       "采取的保守取值（⭐ 这一点必须写进 README 的「未核」清单，⛔ 不许含糊过去）。"
                       " ⚠ `verify_drop_max=0.03` 与 `VERIFY_INT_MIN=0.60` 都是**未核**的本模型常数。")
    return _bad(sid, name, src, tier, f"{r_ok.status}/{r_seco.status}/{r_light.status}",
                "OK/UNCONFIRMED/UNCONFIRMED", "三态各到位", s)


# ======================================================================
# A9 -- CS 场地回归：可识别 + 不可与跑台口径互换        REPRO（结构）
# ======================================================================
def _hand_fit_cs(ts: Sequence[float], ds: Sequence[float], model: str
                 ) -> Tuple[Optional[float], Optional[float]]:
    """⭐ **独立**的最小二乘实现（⛔ 不复用 model_assess._fit_cs）。

    与 model 侧同一份代数、但**另一条代码路径** ⇒ 任何实现滑落（例如把 t 当成 min）
    都会在这里现形。返回 (CS m/s, D' m)。
    """
    n = len(ts)
    if n < 2:
        return None, None
    if model == "linear_dt":
        mx = sum(ts) / n
        my = sum(ds) / n
        num = sum((t - mx) * (d - my) for t, d in zip(ts, ds))
        den = sum((t - mx) ** 2 for t in ts)
        if den == 0.0:
            return None, None
        b = num / den
        return b, my - b * mx
    if model == "linear_1_over_t":
        xs = [1.0 / t for t in ts]
        ys = [d / t for d, t in zip(ds, ts)]
        mx = sum(xs) / n
        my = sum(ys) / n
        num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        den = sum((x - mx) ** 2 for x in xs)
        if den == 0.0:
            return None, None
        dp = num / den
        return my - dp * mx, dp
    return None, None


def a9_field_cs_identifiable_not_interchangeable(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A9", "field_cs_identifiable_and_not_interchangeable_with_treadmill"
    tier, src = "REPRO", PUB_BARBOSA
    trials = M._ref_trials()
    try:
        tr = M.op_cs("cs_field", trials, rp)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    if tr.status != M.OK:
        return _bad(sid, name, src, tier, f"status={tr.status}", "OK", "-",
                    f"参考三距离设计下 op_cs 返回 {tr.status}: {tr.note}")
    cs, dp = float(tr.outputs["CS"]), float(tr.outputs["D_prime"])
    cs_kmh = cs / 1000.0 * 60.0
    # (iii) 独立实现逐位一致
    ts = [t for _, t in trials]
    ds = [d for d, _ in trials]
    hs, hd = _hand_fit_cs(ts, ds, rp.cs_fit_model)
    indep_ok = (hs is not None and hd is not None
                and abs(hs * 60.0 - cs) < 1e-9 * max(1.0, abs(cs))
                and abs(hd - dp) < 1e-9 * max(1.0, abs(dp)))
    tread_low_kmh = 14.3          # Barbosa 2025 的**较低**那一次 T10 重测
    not_inter_ok = cs_kmh < tread_low_kmh
    s = (f"三距离设计 {[ (d, t) for d, t in trials ]} → CS = {cs:.4f} m/min "
         f"(= {cs_kmh:.3f} km/h)、D′ = {dp:.3f} m ；"
         f"口径 {rp.cs_fit_model} ；独立手算回归 = {hs*60.0 if hs else None} m/min "
         f"⇒ 逐位一致 = {indep_ok} ；"
         f"CS {cs_kmh:.3f} < 跑台 T10 低值 {tread_low_kmh} km/h ⇒ 不可互换 = {not_inter_ok} ；"
         f"cs_min_trials={rp.cs_min_trials}")
    if indep_ok and not_inter_ok:
        return _ok(sid, name, src, tier, f"{cs_kmh:.3f} km/h",
                   f"< {tread_low_kmh} km/h（跑台 T10）", "严格小于 + 残差 < 1e-9",
                   s + "  ⚠ 已披露：这个三距离设计**是本包的**，⛔ 不是 Barbosa 的原始数据 ⇒ "
                       "「低于跑台值」是一条**量级级**的一致性核对，⛔ 不是复现某个发表数。"
                       "Barbosa 的 r = 0.83 (**R² = 68%**，逐字) 加上结论逐字"
                       "「**do not replace the conventional procedure for CS assessment**」"
                       "正是「两个口径相关但不能互换」的**直接一手证据**。"
                       "Barbosa 的场地距离是 1200/2400/3600 m，本包的 2400/3600/5400 m 与之不同。")
    return _bad(sid, name, src, tier, f"CS {cs_kmh:.3f} km/h indep={indep_ok}",
                f"< {tread_low_kmh} km/h 且独立实现一致", "严格小于 + 残差 < 1e-9", s)


# ======================================================================
# A10 -- 四个拟合模型给四个 D′（Lanzarini 2025）      LIMIT（自退役）
# ======================================================================
def a10_four_models_four_dprime(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A10", "cs_fit_model_changes_dprime_materially"
    tier, src = "LIMIT", PUB_LANZARINI
    retires = ("本包改为「D′ 不带口径就不许输出」时（或只剩一个口径时），本 fact 变红 "
               "⇒ 届时改写成 CONFORM。")
    trials = M._ref_trials()
    ts = [t for _, t in trials]
    ds = [d for d, _ in trials]
    try:
        a = M.op_cs("cs_field", trials, replace(rp, cs_fit_model="linear_dt"))
        b = M.op_cs("cs_field", trials, replace(rp, cs_fit_model="linear_1_over_t"))
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    if a.status != M.OK or b.status != M.OK:
        return _bad(sid, name, src, tier, f"{a.status}/{b.status}", "OK/OK", "-",
                    f"两个口径至少一个非 OK: {a.note} | {b.note}")
    d1, d2 = float(a.outputs["D_prime"]), float(b.outputs["D_prime"])
    c1, c2 = float(a.outputs["CS"]), float(b.outputs["CS"])
    rel = abs(d1 - d2) / ((d1 + d2) / 2.0)
    s = (f"linear_dt: CS = {c1:.3f} m/min、D′ = {d1:.3f} m ；"
         f"linear_1_over_t: CS = {c2:.3f} m/min、D′ = {d2:.3f} m ；"
         f"D′ 相对差 = {rel:.4%} > 5% ?")
    if rel > 0.05:
        return _ok(sid, name, src, tier, f"ΔD′ = {rel:.2%}", "> 5%", "严格 > 5%",
                   s + "  ⭐ 这是**限制**不是故障：本包的 D′ 与 CS **必须带口径**才有意义，"
                       "而调用方很容易把两个口径的 D′ 当成同一个量。"
                       "⚠ 已核：Lanzarini 2025 确实把 **四个模型并列**使用（`linear d-t` / "
                       "`linear 1/t` / `2-hyp` / `3-hyp`）；⛔ **未核**：该文**没有**逐一报出四个 D′ 的"
                       "数值差（摘要给的是它们与 ASR/MSR 的相关 r = 0.58–0.77）⇒ "
                       "「ΔD′ 有实质性差异」这一条**只由本包自己实测**（7.84%），"
                       "⛔ 不许把文献当它的靠山。", retires)
    return _bad(sid, name, src, tier, f"ΔD′ = {rel:.2%}", "> 5%", "严格 > 5%",
                s + "  ⇒ 两个口径的 D′ 已趋同（可能因为喂靶筛掉了区分点）；按 self_retires_when 处理。",
                retires)


# ======================================================================
# A11 -- RE 的测点是协议输入（Alda-Blanco 2026）      CONFORM
# ======================================================================
def a11_re_protocol_design_is_an_input(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A11", "re_protocol_design_resolves_the_published_cv"
    tier, src = "CONFORM", PUB_ALDA
    try:
        sem = RE_CV_INTERDAY_PCT / math.sqrt(rp.re_sessions)
        vvo2 = rp.vo2max_ref_ml_kg_min / (rp.cost_ref_ml_kg_km / 1000.0)   # m/min
        sp = rp.re_protocol_speed_kmh * 1000.0 / 60.0
        frac = sp / vvo2
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    a = sem <= RE_SEM_MAX_PCT
    b = 0.30 < frac < 0.80
    c = rp.re_trial_min >= 3.0
    d = rp.re_session_gap_d >= 1.0
    s = (f"设计：{rp.re_sessions:.0f} 次 × {rp.re_trial_min:.0f} min @ "
         f"{rp.re_protocol_speed_kmh} km/h，间隔 {rp.re_session_gap_d:.0f} d ；"
         f"SEM = 日间CV {RE_CV_INTERDAY_PCT}%/√n = {sem:.4f}% <= {RE_SEM_MAX_PCT}% = {a} ; "
         f"测点/vVO2max_ref = {sp:.2f}/{vvo2:.2f} = {frac:.4f}，要求 0.30 < f < 0.80 = {b} ; "
         f"单次 {rp.re_trial_min:.0f} min >= 3 = {c} ; 间隔 {rp.re_session_gap_d:.0f} d >= 1 = {d}")
    if a and b and c and d:
        return _ok(sid, name, src, tier, f"SEM {sem:.3f}%、f = {frac:.3f}",
                   f"<= {RE_SEM_MAX_PCT}%; 0.30–0.80", "双侧", s +
                   "  ⚠⚠ 已披露：「ICC 0.917–0.945 → CV ≈ 1%/2%」这个**换算**是本包做的"
                   "（ICC→CV 需要额外假设）⇒ 该 CV **未核**；本 fact 断言的是"
                   "「声明的设计**足够**达到它自己要分辨的效应」，是该设计的一致性条件，"
                   "⛔ 不是对 Alda-Blanco 数值的复现。")
    return _bad(sid, name, src, tier, f"sem={sem:.4f} f={frac:.4f} c={c} d={d}",
                f"<= {RE_SEM_MAX_PCT}%; 0.30–0.80; >=3min; >=1d", "双侧", s)


# ======================================================================
# A12 -- 交叉训练不许声称剂量阈值（Menges 2026）      CONFORM
# ======================================================================
def a12_xtr_must_not_claim_a_dose_threshold(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A12", "cross_training_must_not_claim_a_dose_threshold"
    tier, src = "CONFORM", PUB_MENGES
    try:
        dr = M.dose_response("xtr_transfer", rp)
        e1 = M.dose_effect("xtr_transfer", 1.0, rp)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    a = abs(dr.d_min) < 1e-12
    b = dr.e_max <= XTR_G_CI_HI + 1e-12
    c = e1 > 0.0
    s = (f"d_min = {dr.d_min}（要求 == 0）= {a} ; "
         f"e_max = {dr.e_max} <= Menges 的 95%CI 上端 {XTR_G_CI_HI} = {b} ; "
         f"极低剂量（1 min/week）的效应 = {e1:.6f} > 0 = {c} ; "
         f"thr_prov={dr.thr_prov} sat_prov={dr.sat_prov}")
    if a and b and c:
        return _ok(sid, name, src, tier, f"d_min = {dr.d_min}、e_max = {dr.e_max}",
                   f"d_min = 0、e_max <= {XTR_G_CI_HI}", "双侧", s +
                   "  ⭐ 三个方向：(a) ⛔ **不许有剂量阈值** —— Menges 的剂量轴"
                       "**从未被扫过**（证据只来自 >=4 周的 RCT，n = 7）⇒ 声称「交叉训练要到多少量才有效」"
                       "是超出证据的；(b) 声称的迁移上限不许超过文献的 CI 上端；"
                       "(c) 任何正剂量都给出 > 0 的效应（= 没有隐含阈值）。")
    return _bad(sid, name, src, tier, f"d_min={dr.d_min} e_max={dr.e_max} e1={e1}",
                f"0 / <= {XTR_G_CI_HI} / > 0", "双侧", s)


# ======================================================================
# A13 -- 跑台坡度策略必须**可见**且**改数**（Bottura 2026）   CONFORM
# ======================================================================
def a13_incline_policy_visible_and_consequential(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A13", "incline_policy_is_visible_and_changes_the_number"
    tier, src = "CONFORM", PUB_BOTTURA
    vo2, sp = 40.0, 13.0 * 1000.0 / 60.0
    try:
        z = M.op_re("re_steadystate", vo2, sp, 0.0, "zero", rp)
        o = M.op_re("re_steadystate", vo2, sp, 1.0, "one_pct", rp)
        i = M.op_re("re_steadystate", vo2, sp, 1.0, "individualized", rp)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    if z.status != M.OK or o.status != M.OK or i.status != M.OK:
        return _bad(sid, name, src, tier, f"{z.status}/{o.status}/{i.status}", "OK/OK/OK",
                    "-", f"三种策略下至少一个非 OK: {z.note} | {o.note} | {i.note}")
    rz, ro, ri = float(z.outputs["RE"]), float(o.outputs["RE"]), float(i.outputs["RE"])
    ratio_ok = abs(ro / rz - (1.0 + rp.incline_delta_frac)) < 1e-12
    differ_ok = ro != rz
    ind_ok = abs(ri - ro) < 1e-9          # 1% 坡度下两条口径重合
    labelled = (z.outputs.get("policy") == "zero" and o.outputs.get("policy") == "one_pct")
    s = (f"RE(0% 口径) = {rz:.6f} ; RE(1% 口径) = {ro:.6f} ; RE(个体化 @1%) = {ri:.6f} ; "
         f"比值 − 1 = {ro/rz - 1.0:.9f} vs incline_delta_frac = {rp.incline_delta_frac} "
         f"= {ratio_ok} ; 换策略确实改数 = {differ_ok} ; 1% 处两口径重合 = {ind_ok} ; "
         f"结果带 policy 标签 = {labelled}")
    if ratio_ok and differ_ok and ind_ok and labelled:
        return _ok(sid, name, src, tier, f"{rz:.4f} -> {ro:.4f} ({ro/rz:.6f}×)",
                   f"× (1 + {rp.incline_delta_frac})", "残差 < 1e-12", s +
                   "  ⭐ Bottura 2026 的结论是「**固定 1% 不普遍适用**」⇒ 本包的落地形状是"
                   "「策略必须(a)写进结果、(b)换策略就改数」，两样都在这条断言里。"
                   " ⚠ `incline_delta_frac = 0.02` 是**未核**的本模型常数。")
    return _bad(sid, name, src, tier, f"ratio_ok={ratio_ok} differ={differ_ok}",
                f"× (1 + {rp.incline_delta_frac})", "残差 < 1e-12", s)


# ======================================================================
# A14 -- 跑坡机能耗的坡度锚点（Osgnach 2025）        CALIB
# ======================================================================
def a14_treadmill_incline_cost_anchors(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A14", "treadmill_incline_cost_anchored_at_10_and_20_pct"
    tier, src = "CALIB", PUB_OSGNACH
    try:
        e0 = M.dose_effect("tminc_cost", 0.0, rp)
        e10 = M.dose_effect("tminc_cost", 10.0, rp)
        e20 = M.dose_effect("tminc_cost", 20.0, rp)
        e25 = M.dose_effect("tminc_cost", 25.0, rp)
        dr = M.dose_response("tminc_cost", rp)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    a = abs(e0) < 1e-12                        # 律 D4：0% 坡度上爬升代价恒为 0
    b = abs(e10 - 0.5) < 1e-9                  # e_max 的前半 ⇒ 线性插值的中点在 10%
    c = abs(e20 - dr.e_max) < 1e-9             # 20% = 实测上限 ⇒ 饱和
    d = abs(e25 - dr.e_max) < 1e-9             # 20% 以上不外推
    s = (f"e(0%) = {e0:.6f}、e(10%) = {e10:.6f}、e(20%) = {e20:.6f}、e(25%) = {e25:.6f} ; "
         f"d_min={dr.d_min} d_sat={dr.d_sat} e_max={dr.e_max} ; "
         f"三个恒等 + 饱和外推 = {a}{b}{c}{d}")
    if a and b and c and d:
        return _ok(sid, name, src, tier,
                   f"0 / {e10:.3f} / {e20:.3f} / {e25:.3f}", "0 / 0.5 / e_max / e_max",
                   "残差 < 1e-9", s + "  ⭐ 把 Osgnach 的**两个实测点**当线性插值的锚，"
                       "同时钉住 0% 的零代价恒等式（律 D4）与 20% 以上的**不外推**。"
                       "⚠ `d_sat=20` 是**外推边界**不是实测拐点值，未核。")
    return _bad(sid, name, src, tier, f"{e0}/{e10}/{e20}/{e25}", "0 / 0.5 / e_max / e_max",
                "残差 < 1e-9", s)


# ======================================================================
# A15 -- 缓和的**两个带**（Menzies 2010）           CONFORM
# ======================================================================
def a15_cooldown_two_bands(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A15", "cooldown_clearance_has_two_bands"
    tier, src = "CONFORM", PUB_MENZIES
    try:
        e40 = M.dose_effect("wucd_clear", 0.40, rp)
        e60 = M.dose_effect("wucd_clear", 0.60, rp)
        e90 = M.dose_effect("wucd_clear", 0.90, rp)
        e20 = M.dose_effect("wucd_clear", 0.20, rp)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    a = e60 > e40                       # Menzies 的方向：60-100% LT 快于 0-40% LT
    b = abs(e90 - e60) < 1e-12          # 上带内饱和（原文只给两个带，不给拐点）
    c = abs(e20) < 1e-12                # 下带端点仍在阈值之下 ⇒ 0
    d = rp.cooldown_slow_band_hi < rp.cooldown_fast_band_lo
    e = (0.0 < rp.cooldown_slow_band_hi <= 1.0) and (0.0 < rp.cooldown_fast_band_lo <= 1.0)
    s = (f"清除率 e(0.20/0.40/0.60/0.90) = {e20:.9f}/{e40:.9f}/{e60:.9f}/{e90:.9f} ; "
         f"60%LT > 40%LT = {a} ; 带内饱和 = {b} ; 下带端为 0 = {c} ; "
         f"带序 slow {rp.cooldown_slow_band_hi} < fast {rp.cooldown_fast_band_lo} = {d} ; "
         f"两带都在 (0, 1] = {e}")
    if a and b and c and d and e:
        return _ok(sid, name, src, tier, f"e(60)={e60:.4f} > e(40)={e40:.4f}",
                   "方向 + 带序", "严格 > 0 + 残差 < 1e-12", s +
                   "  ⚠⚠ 已披露：原文只给**两个带**（0–40% 与 60–100% LT），⛔ **没给拐点** ⇒ "
                   "[0.40, 0.60] 是本包的**未标定插值段**；本 fact 只断言**方向与带序**，"
                   "⛔ 不把这条曲线当处方换算表。")
    return _bad(sid, name, src, tier, f"a={a} b={b} c={c} d={d} e={e}", "全为真", "-", s)


# ======================================================================
# A16 -- MLSS 不是一次测试能给的量（Heck 2024 / Beneke 2024）  CONFORM
# ======================================================================
def a16_mlss_is_not_a_single_test_quantity(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A16", "mlss_is_not_a_single_test_quantity"
    tier, src = "CONFORM", PUB_HECK24 + " ;; " + PUB_BENEKE
    try:
        a = abs(rp.mlss_rise_max - 1.0) < 1e-12
        b = abs(rp.mlss_bout_min - 30.0) < 1e-12
        c = rp.mlss_equiv_la_hi > rp.mlss_equiv_la_lo
        # ⛔ 本包**不许**存在一个「一次测试算 MLSS」的算子
        d = not any(hasattr(M, n) for n in ("op_mlss", "op_mmss", "op_mmss_from_single"))
        syms = M.vocab_syms()
        e = ("MLSS" in syms) and ("MMSS" in syms)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"判据 rise_max = {rp.mlss_rise_max}（要求 1.0）= {a} ; "
         f"负荷时长 bout_min = {rp.mlss_bout_min:.0f}（要求 30）= {b} ; "
         f"MLSS 等效带 = [{rp.mlss_equiv_la_lo:.2f}, {rp.mlss_equiv_la_hi:.2f}] 是**带**不是点 = {c} ; "
         f"本包无「单次测试算 MLSS」算子 = {d} ; VOCAB 同时有 MLSS 与 MMSS = {e}")
    if a and b and c and d and e:
        return _ok(sid, name, src, tier, f"rise<{rp.mlss_rise_max} / {rp.mlss_bout_min:.0f}min",
                   "1.0 / 30 min / 带", "双侧", s +
                   "  ⭐ (d) 是一条**结构守卫**：本协议要 2–5 次 30 min 会诊，⛔ 不是一次测试能给的；"
                   "若有人给本包加一个「单次算 MLSS」的算子，这条会红 ⇒ 强制他去读协议行。"
                   " ✅ Heck & Wackerhage 2024 **摘要逐字**背书这条结构守卫："
                   "「impractical for performance testing as it requires **too many exercise bouts**, "
                   "but it is a **gold standard**」。"
                   "  ⚠ 关于「MLSS 处的 [La] 不是定值」：本包曾引 Beneke 2024 的「3.8–6.0」当"
                   "**跑步人群的** [La] 带 —— ⛔ 那是误读（见 `PUB_BENEKE`：那两个数是**同一批人在"
                   "两种自行车踏频下**的 MLSS）⇒ 「不是定值」这条**仍然成立**（Heck 2024 说它当初"
                   "就是为了检验「是否真在 4 mmol/L」），但本包**拿不出跑步人群的 [La] 带宽** ⇒ "
                   "`mlss_equiv_la_lo/hi` 记**未核**。")
    return _bad(sid, name, src, tier, f"a={a} b={b} c={c} d={d} e={e}", "全为真", "-", s)


# ======================================================================
# A17 -- FULT 算子**不内置** 90–94% 带（律 F3 的 fact 版）   CONFORM
# ======================================================================
def a17_fult_band_is_not_built_in(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A17", "fult_operator_does_not_build_in_the_90_94_band"
    tier, src = "CONFORM", (
        "Joyner 1991 / Joyner & Coyle 2008：**世界级跑者在 MMSS 附近利用 ~90–94% VO2max** —— "
        "⚠ 这个带是**对照值**；本轮 WebSearch 未取回该带的一手逐字出处 ⇒ **未核**。"
        "本 fact 断言的是「它**没被写进算子**」，⛔ 不是断言该带正确")
    try:
        f09 = M.op_fult(80.0, 72.0, rp)
        f_in = M.op_fult(80.0, 74.0, rp)         # 0.925 落在 90–94% 带内
        f_hi = M.op_fult(80.0, 76.0, rp)         # 0.95 在带**之上** ⇒ ⛔ 不许被当成天花板
        f_over = M.op_fult(80.0, 81.0, rp)       # 1.0125 > 上限 ⇒ 物理不可实现
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    if f09.status != M.OK:
        return _bad(sid, name, src, tier, f"{f09.status}", "OK", "-",
                    f"op_fult(80,72) 返回 {f09.status}: {f09.note}")
    a = abs(float(f09.outputs["FULT"]) - 72.0 / 80.0) < 1e-15
    b = f_in.status == M.OK
    c = f_hi.status == M.OK
    d = f_over.status == M.INVALID
    s = (f"FULT(80,72) = {f09.outputs['FULT']}（要求逐位 = 0.9）= {a} ; "
         f"FULT(80,74) = {f_in.outputs.get('FULT')} ⇒ {f_in.status}（带**内**无特殊处理）= {b} ; "
         f"FULT(80,76) = {f_hi.outputs.get('FULT')} ⇒ {f_hi.status}（带**上**无天花板）= {c} ; "
         f"FULT(80,81) = {f_over.outputs.get('FULT_attempted')} > 上限 ⇒ {f_over.status} = {d}")
    if a and b and c and d:
        return _ok(sid, name, src, tier, "0.9 / 0.925 / 0.95 / INVALID",
                   "无内置带 + 上限 1.0", "残差 < 1e-15 / 三态", s +
                   "  ⭐ 若把 90–94% 写进算子当边界，这条会红 —— 那正是**循环论证**"
                   "（用对照值定义被对照的量）。⚠ 100% 这一端**是**硬边界（物理不可实现），"
                   "而 90–94% 这一端**不是**。")
    return _bad(sid, name, src, tier, f"a={a} b={b} c={c} d={d}", "全为真", "-", s)


# ======================================================================
# A18 -- 负分段方向（2026 世界纪录）                PRED
# ======================================================================
def a18_negative_split_direction(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A18", "model_must_not_predict_a_positive_split"
    tier, src = "PRED", PUB_SUB2 + " ;; " + PUB_JOYNER
    try:
        obs_gap = PUB_SUB2_H2_S - PUB_SUB2_H1_S          # 观测（不依赖模型）
        tr = M.op_marathon_time(rp.vo2max_ref_ml_kg_min, rp.fult_ref,
                                rp.cost_ref_ml_kg_km, rp)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    if tr.status != M.OK:
        return _bad(sid, name, src, tier, f"status={tr.status}", "OK", "-",
                    f"op_marathon_time 返回 {tr.status}")
    pred_gap = float(tr.outputs["half_gap_s"])
    a = obs_gap < 0.0
    b = rp.m_fade_frac <= 0.0
    c = abs(pred_gap) < 1e-9
    s = (f"**观测**（不依赖模型）：前半 {PUB_SUB2_H1_S:.0f} s、后半 {PUB_SUB2_H2_S:.0f} s "
         f"⇒ 分段差 = {obs_gap:+.0f} s < 0 = {a} ; "
         f"模型 m_fade_frac = {rp.m_fade_frac} <= 0 = {b} ; "
         f"m_fade_frac = 0 时模型预测的分段差 = {pred_gap:.9f} s ⇒ 均分 = {c}")
    if a and b and c:
        return _ok(sid, name, src, tier, f"观测 {obs_gap:+.0f} s / 模型 m_fade={rp.m_fade_frac}",
                   f"观测 < 0 且 m_fade <= 0", "方向一致 + 零分段残差 < 1e-9", s +
                   "  ⚠ 已披露：(a) 是**观测**，它恒真（⛔ 不算断言）；**断言是 (b)** —— "
                   "模型不许带一个**正**疲劳衰减（那会预测正分段，与实际纪录方向相反）。"
                   " (c) 钉住 fade=0 ⇒ 严格均分，即模型没有偷偷引入别的分段机制。"
                   " ⚠ 88 s 的负分段是**一次**观测（n = 1）⇒ 本 fact 用它的**方向**，"
                   "⛔ 不拿它的**幅度**当拟合目标。")
    return _bad(sid, name, src, tier, f"a={a} b={b} c={c}", "全为真", "-", s)


# ======================================================================
# A19 -- DHR 的剂量锚点（Lima 2018）               CALIB
# ======================================================================
def a19_downhill_dose_anchor(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A19", "downhill_dose_anchor_lands_inside_the_dose_response"
    tier, src = "CALIB", PUB_LIMA
    try:
        d_ref = M.downhill_dose(-rp.downhill_ref_grade_pct, rp.downhill_ref_dur_min,
                                rp.downhill_ref_int)
        d_exact = M.downhill_dose(-15.0, 30.0, 0.70)
        dr = M.dose_response("dhr_ecc", rp)
        e = M.dose_effect("dhr_ecc", d_ref, rp)
        # 三条单调性（剂量是**三轴**的）
        m_g = M.downhill_dose(-20.0, 30.0, 0.70) > M.downhill_dose(-15.0, 30.0, 0.70)
        m_d = M.downhill_dose(-15.0, 40.0, 0.70) > M.downhill_dose(-15.0, 30.0, 0.70)
        m_i = M.downhill_dose(-15.0, 30.0, 0.90) > M.downhill_dose(-15.0, 30.0, 0.70)
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    a = abs(d_exact - 315.0) < 1e-9
    b = dr.d_min < d_ref < dr.d_sat
    c = e > 0.0
    d = m_g and m_d and m_i
    s = (f"锚点 (−15%, 30 min, 0.70) ⇒ AU = {d_exact:.3f}（要求 315）= {a} ; "
         f"由 rp 的参考三元组 (−{rp.downhill_ref_grade_pct}%, {rp.downhill_ref_dur_min} min, "
         f"{rp.downhill_ref_int}) 得 AU = {d_ref:.3f} ⇒ 落在开区间 "
         f"({dr.d_min}, {dr.d_sat}) 内 = {b} ; 效应 e = {e:.6f} > 0 = {c} ; "
         f"三轴严格单调（坡度/时长/强度）= {d}")
    if a and b and c and d:
        return _ok(sid, name, src, tier, f"AU = {d_ref:.1f}, e = {e:.4f}",
                   f"AU ∈ ({dr.d_min}, {dr.d_sat})", "开区间 + 三轴单调", s +
                   "  ⚠⚠ 已披露：(a) 的 315 AU 是**本包的编码**（|坡度%| × min × 强度分数），"
                   "⛔ 不是 Lima 的发表值 —— Lima 给的是**协议**。"
                   "✅ **摘要逐字已核**：坡度 **−15%**、时长 **30 min**；"
                   "⚠ **未核**：强度「**70% VO2peak**」**不在摘要里**；"
                   "⚠⚠ 而且受试者是 **30 名未训练男性**，载体是「等长预处理的保护效应」研究"
                   "（其落点是 RE 与肌损伤标志物），⛔ **不是**一条跑者的下坡剂量-反应曲线 ⇒ "
                   "把 −15%/30 min 当**马拉松跑者的**离心负荷锚点是一次**人群+语境外推**。"
                   " `dhr_ecc` 的 d_min=30 / d_sat=600 是**未核**的本模型常数。"
                   " ⭐ 本 fact 承重的是：**锚点落在剂量-响应的可分辨区间内**（不是 0 效应，也没饱和）。")
    return _bad(sid, name, src, tier, f"AU {d_ref:.3f} e {e:.6f} m={d}", "315 AU 且 0 < e < e_max",
                "开区间 + 三轴单调", s)


# ======================================================================
# A20 -- 10 km + 1000 m 场地协议的恢复段是协议输入（Billat 2001）  CONFORM
# ======================================================================
def a20_tt_field_recovery_is_a_protocol_input(rp: M.AssessmentParams) -> FactResult:
    sid, name = "A20", "field_tt_protocol_fixes_the_recovery_segment"
    tier, src = "CONFORM", PUB_BILLAT
    try:
        a = rp.tt_rest_min >= 1.0
        b = rp.tt_rest_min <= 30.0
        proto = M.PROTOCOL_BY_KEY.get("tt_10k_field")
        c = (proto is not None
             and any("1000 m" in st for st in proto.steps)
             and any("10 km" in st for st in proto.steps))
    except Exception as exc:                                  # noqa: BLE001
        return _err(sid, name, src, tier, f"raised: {exc!r}")
    s = (f"恢复段 tt_rest_min = {rp.tt_rest_min:.1f} min ；"
         f"下界 >= 1 min = {a} ；上界 <= 30 min = {b} ；"
         f"协议行逐字含「10 km」与「1000 m」= {c}")
    if a and b and c:
        return _ok(sid, name, src, tier, f"{rp.tt_rest_min:.1f} min", "[1, 30] min", "双侧闭区间",
                   s + "  ⭐ **双向**夹逼：恢复太短 ⇒ 1000 m 不是**新鲜态**峰值；"
                       "恢复太长 ⇒ 它不再是「10 km 之后的残余能力」⇒ 两端都改变这个量是什么。"
                       " ⚠ Billat 2001 摘要自身矛盾（r = −0.73 与「解释 59% 方差」，"
                       "0.73² = 0.533 ≠ 0.59）⇒ 本 fact ⛔ 不引用任何相关/方差数，只用它的**协议形状**。")
    return _bad(sid, name, src, tier, f"a={a} b={b} c={c} tt_rest_min={rp.tt_rest_min}",
                "[1, 30] min 且协议行逐字含两个距离", "双侧闭区间", s)


FACTS = [
    a1_joyner_three_factor,
    a2_joyner_ceiling_vs_2026_wr,
    a3_cost_is_first_class_input,
    a4_re_unit_identity,
    a5_dmax_is_not_obla,
    a6_stage_duration_shifts_criterion,
    a7_obla_biased_proxy_of_mlss,
    a8_verify_phase_not_replaceable,
    a9_field_cs_identifiable_not_interchangeable,
    a10_four_models_four_dprime,
    a11_re_protocol_design_is_an_input,
    a12_xtr_must_not_claim_a_dose_threshold,
    a13_incline_policy_visible_and_consequential,
    a14_treadmill_incline_cost_anchors,
    a15_cooldown_two_bands,
    a16_mlss_is_not_a_single_test_quantity,
    a17_fult_band_is_not_built_in,
    a18_negative_split_direction,
    a19_downhill_dose_anchor,
    a20_tt_field_recovery_is_a_protocol_input,
]

FACT_ID = {fn(M.AssessmentParams()).id: fn for fn in FACTS}


# ======================================================================
# 喂靶：每条 fact 的**具名坏输入**（准则 10）
#   ⚠ 只许扰动**模型输入**（AssessmentParams 的字段）；`PUB_*` 是期望，⛔ 不许出现在这里。
#   ⚠ 每条都必须是**一个真实存在过的、被拒绝的建模选择** ——
#     ⛔ 不是「把 ok 改成 False」，那什么都没证到。
# ======================================================================
BAD_INPUTS: Dict[str, List[Dict]] = {
    # Joyner 三因子：三个输入各打一次（都让 t 跑出 25 s 容差）
    "A1": [{"vo2max_ref_ml_kg_min": 60.0}, {"fult_ref": 0.60},
           {"cost_ref_ml_kg_km": 160.0}],
    # 世界纪录夹逼的两端
    "A2": [{"marathon_wr_s": 7078.0}, {"marathon_wr_s": 8000.0}],
    # 成本退化成「所有人一个常数」⇒ 不再是一等输入
    "A3": [{"cost_mode": "nominal"}, {"cost_mode": "nominal", "cost_nominal": 999.0}],
    # 反向报法 / 未知报法 / 能量当量取错
    "A4": [{"re_ratio_mode": "speed_over_vo2"}, {"re_ratio_mode": "junk_mode"},
           {"kj_per_l_o2": 30.0}],
    # 曲线拉平 / 判据点跑出曲线 / 退化阈取到不可实现的高值 / LT1 判据取荒谬值
    "A5": [{"lt_curve_curvature": 0.02, "lt_curve_base": 3.0, "lt_curve_amp": 1.0},
           {"obla_level": 1.0}, {"lt_dmax_degeneracy_frac": 1.0},
           {"lt_base_rise_lo": 3.5}],
    # 级时长敏感性归零 / 反向 / 参考级时长退到不可能
    "A6": [{"stage_dur_sensitivity": 0.0}, {"stage_dur_sensitivity": -0.01},
           {"stage_dur_ref_min": 0.5}],
    # OBLA 本身被改动 / 偏差限被放到打不中 / MLSS 等效带倒置 / 级时长对不再钉在发表对上
    "A7": [{"obla_level": 3.5}, {"obla_bias_limit": 0.6}, {"mlss_equiv_la_hi": 3.0},
           {"mlss_stage_hi_min": 5.5}],
    # 允许二级判据替代 / 验证相跌幅阈反向 + 向上修正
    "A8": [{"secondary_ok": 1.0},
           {"verify_drop_max": -1.0, "vo2_reach_correction_frac": 0.10}],
    # 试验数不够 / 时长筛掉到不可识别 / 口径换成一个**已被否决的**模型
    # ⚠ 第三条是**构造层拒绝**（未知口径 ⇒ raise KeyError ⇒ status=ERROR），⛔ 不是走断言变红；
    #   ✅ 它计入 reddened_count，但 A9 的 reddened 仍由**前两条**的强红 FAIL 承重
    #   （⛔ 若只剩第三条，该 fact 就会因为 n_fail==0 而被标 reddened=False）。
    "A9": [{"cs_min_trials": 4}, {"cs_min_trial_s": 900.0},
           {"cs_fit_model": "hyperbolic_3p"}],
    # 时长筛选把两个口径筛成同一个 / 试验数不够
    "A10": [{"cs_min_trial_s": 500.0}, {"cs_min_trials": 4}],
    # 次数降到 1 / 测点跑到 VO2max 附近 / 恢复间隔归零 / 单次时长不够到稳态
    "A11": [{"re_sessions": 1.0}, {"re_protocol_speed_kmh": 24.0},
            {"re_session_gap_d": 0.0}, {"re_trial_min": 1.0}],
    # 声称一个剂量阈值 / 声称的上限超出文献 CI
    "A12": [{"drs_override": {"xtr_transfer": {"d_min": 60.0}}},
            {"drs_override": {"xtr_transfer": {"e_max": 0.90}}}],
    # 1% 修正量归零 ⇒ 换策略不再改数
    "A13": [{"incline_delta_frac": 0.0}],
    # 饱和点被推到 30% / 阈值被抬到 5%
    "A14": [{"drs_override": {"tminc_cost": {"d_sat": 30.0}}},
            {"drs_override": {"tminc_cost": {"d_min": 5.0}}}],
    # 清除效应对任何强度都为 0 / 两带倒置 / 上带越界
    "A15": [{"drs_override": {"wucd_clear": {"e_max": 0.0}}},
            {"cooldown_slow_band_hi": 0.70}, {"cooldown_fast_band_lo": 1.2}],
    # 上升判据被放宽 / 负荷时长被缩短 / 等效带倒置
    "A16": [{"mlss_rise_max": 1.5}, {"mlss_bout_min": 20.0}, {"mlss_equiv_la_hi": 3.0}],
    # 把 90–94% 的上端当硬天花板 / 分母换成全体名义值
    "A17": [{"fult_ceiling": 0.94},
            {"fult_denominator_mode": "nominal", "fult_nominal_vo2max": 100.0}],
    # 模型带一个正疲劳衰减 ⇒ 预测正分段
    "A18": [{"m_fade_frac": 0.05}],
    # 锚点三元组各退一轴 ⇒ AU 掉到阈值之下
    "A19": [{"downhill_ref_grade_pct": 1.0}, {"downhill_ref_dur_min": 1.0},
            {"downhill_ref_int": 0.05}],
    # 恢复段归零 / 恢复段太长
    "A20": [{"tt_rest_min": 0.0}, {"tt_rest_min": 120.0}],
}

SELFTEST_MUST_FAIL = set(BAD_INPUTS)


def apply_override(base: M.AssessmentParams, override: Dict) -> M.AssessmentParams:
    """⛔ 只改**模型输入**（`AssessmentParams` 的字段）；⛔ 不动 `PUB_*` 期望常数。

    未知键**抛 KeyError**（⛔ 不静默忽略 —— 一个被忽略的喂靶键会让该 fact 假绿）。
    `drs_override` 的子字典**合并**进已有覆盖（⛔ 不是整体替换）。
    """
    fields = set(M.AssessmentParams.__dataclass_fields__)
    kw: Dict[str, object] = {}
    for k, v in override.items():
        if k not in fields:
            raise KeyError(f"apply_override: {k!r} 不是 AssessmentParams 的字段 —— "
                           f"⛔ 喂靶键不许被静默忽略")
        if k == "drs_override":
            merged: Dict[str, Dict] = {kk: dict(vv) for kk, vv in base.drs_override.items()}
            for sub, kv in (v or {}).items():
                merged.setdefault(sub, {}).update(kv)
            kw[k] = merged
        else:
            kw[k] = v
    return replace(base, **kw)


# ======================================================================
# ③ NOOP_INPUTS —— 每条事实的**无关扰动**（应当**保持绿**）
# ----------------------------------------------------------------------
# ⚠ 为什么必须**非平凡**：空覆盖 `{}` 对该事实**恒等** ⇒ 「保持绿」是**恒真**的，什么都没证到。
#   ⇒ 每条都**必须真的动过某个量**：`control_audit` 的 `perturbation_real` 会把它
#     拿到**全部**事实下跑一遍，要求 ≥1 条**别的**事实的 `sim` 变了。
#     ⭐「无关」= 对**本事实**无关，⛔ 不是对**模型**无关。
#   ⚠ 本表偏**跨算子族**取（协议面 ↔ 判据面 ↔ 课型剂量面），这样物证最强。
NOOP_INPUTS: Dict[str, List[Dict]] = {
    "A1":  [{"lt_curve_amp": 0.45}],                       # 乳酸曲线幅度 vs 三因子时间
    "A2":  [{"lt_curve_amp": 0.44}],                       # 乳酸曲线幅度 vs 世界纪录夹逼
    "A3":  [{"marathon_m": 42000.0}],                      # 赛程长度 vs 成本是一等输入
    "A4":  [{"stage_dur_sensitivity": 0.005}],             # 级时长敏感性 vs 单位恒等
    "A5":  [{"downhill_ref_int": 0.60}],                   # 下坡剂量 vs Dmax/OBLA 分家
    "A6":  [{"vo2max_ref_ml_kg_min": 83.9}],               # 三因子输入 vs 级时长方向
    "A7":  [{"re_sessions": 5.0}],                         # RE 会话数 vs OBLA 偏差（A11 的沉默量）
    "A8":  [{"mlss_equiv_la_hi": 3.9}],                    # MLSS 等效带 vs 验证相
    "A9":  [{"stage_dur_sensitivity": 0.01}],              # 级时长敏感性 vs CS 可识别性
    "A10": [{"re_protocol_speed_kmh": 14.0}],              # RE 测点 vs 四模型 D′
    "A11": [{"fult_ref": 0.8495}],                         # 分数利用 vs RE 协议设计
    "A12": [{"drs_override": {"wucd_clear": {"d_min": 0.35}}}],   # 缓和起点 vs XTR 阈值
    "A13": [{"drs_override": {"dhr_ecc": {"d_sat": 500.0}}}],     # 下坡饱和点 vs 坡度策略
    "A14": [{"tt_rest_min": 10.0}],                        # 场地恢复段 vs 跑坡机锚点
    "A15": [{"downhill_ref_dur_min": 40.0}],               # 下坡时长 vs 缓和两带
    "A16": [{"re_sessions": 6.0}],                         # RE 次数 vs MLSS 结构
    "A17": [{"cost_ref_ml_kg_km": 199.0}],                 # 成本 vs FULT 无内置带
    "A18": [{"marathon_wr_s": 7160.0}],                    # 世界纪录 vs 负分段方向
    "A19": [{"lt_curve_base": 0.91}],                      # 乳酸曲线基线 vs 下坡剂量锚点
    "A20": [{"obla_level": 4.2}],                          # 阈值判据 vs 场地协议恢复段
}

RED_STATUSES = ("FAIL", "ERROR", "SKIP")      # 与 run_assess.RED 同一把尺子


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
        #     那条扰动**确实动过某个量**（⛔ 不是空喂 ⇒ 「能绿」不是恒真）
        return self.reddened and self.noop_ok and self.perturbation_real


def _run_all(rp: M.AssessmentParams) -> Dict[str, FactResult]:
    out: Dict[str, FactResult] = {}
    for fn in FACTS:
        try:
            r = fn(rp)
        except Exception as exc:                              # noqa: BLE001
            out[fn.__name__] = FactResult("??", fn.__name__, "-", "-", "ERROR",
                                          f"raised: {exc!r}", "-", "-", "-")
            continue
        out[r.id] = r
    return out


def _safe_run(fid: str, rp: M.AssessmentParams) -> FactResult:
    fn = FACT_ID[fid]
    try:
        return fn(rp)
    except Exception as exc:                                  # noqa: BLE001
        return FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                          f"raised: {exc!r}")


def control_audit(rp: Optional[M.AssessmentParams] = None) -> List[FactControl]:
    """⭐ 逐条事实跑**双向**负控。返回记录，⛔ 不改任何模型行为。

    方向 1（坏输入 ⇒ 必须红）：每条事实的 `BAD_INPUTS`
    方向 2（无关扰动 ⇒ 必须绿）：每条事实的 `NOOP_INPUTS`
    ⭐ 附加物证（perturbation_real）：把 no-op 拿到**全部**事实下跑一遍，要求
      ① ≥1 条**别的**事实的 `sim` 变了 ⇒ 证「保持绿」不是**空喂**换来的恒真；
      ② **没有**任何别的事实被它弄红 ⇒ 证这条扰动是**惰性**的（⛔ 一条会顺带打断别处的
         「无关扰动」说明它并不是无关的，那种绿读起来一样好看）。
    """
    rp = rp or M.AssessmentParams()
    base = _run_all(rp)
    recs: List[FactControl] = []
    for fn in FACTS:
        fid = fn(rp).id
        bads = BAD_INPUTS.get(fid, [])
        noops = NOOP_INPUTS.get(fid, [])
        st_bad = [_safe_run(fid, apply_override(M.AssessmentParams(), ov)).status for ov in bads]
        n_red = sum(1 for s in st_bad if s in RED_STATUSES)
        n_fail = sum(1 for s in st_bad if s == "FAIL")
        n_green = 0
        witnesses: List[str] = []
        collateral: List[str] = []
        for ov in noops:
            r_np = _safe_run(fid, apply_override(M.AssessmentParams(), ov))
            if r_np.status == "PASS":
                n_green += 1
            cur = _run_all(apply_override(M.AssessmentParams(), ov))
            changed = [k for k in base if k in cur and cur[k].sim != base[k].sim]
            if changed:
                witnesses.append(",".join(sorted(changed)))
            collateral += sorted(k for k in cur
                                 if k != fid and cur[k].status in RED_STATUSES)
        reddened = (n_red >= 1 and n_fail >= 1)
        note = ""
        if n_red >= 1 and n_fail == 0:
            note = ("⛔ reddened=False：只靠构造层 ERROR 变红（喂靶**未走到断言**）"
                    "⇒ ⛔ 不许写成 PASS")
        if collateral:
            note = ((note + " ; ") if note else "") + (
                f"⚠ no-op 顺带弄红了别的事实 {sorted(set(collateral))}"
                " ⇒ 它不是惰性的（perturbation_real=False）")
        if not bads:
            note = (note + " ; " if note else "") + "⛔ 无坏输入 = 从未被证明会红"
        if not noops:
            note = (note + " ; " if note else "") + "⛔ 无无关扰动 = 「能红」可能是恒红"
        recs.append(FactControl(
            id=fid, bad_input_count=len(bads), reddened_count=n_red, fail_count=n_fail,
            noop_count=len(noops), noop_green_count=n_green,
            reddened=reddened,
            noop_ok=(len(noops) >= 1 and n_green == len(noops)),
            perturbation_real=(bool(witnesses) and not collateral),
            witness=";".join(witnesses), note=note))
    return recs
