"""
model_durability.py -- 第 4 决定因子：生理韧性 / 耐久性（durability, resilience）。

本文件建的是一个**可算的退化通道**：把经典三决定因子（V̇O2max / 阈值 / RE）从
**静态常数**改成**在一次持续运动内随时间退化的轨迹**，并给出
「衰减率 rho」「拐点 t0」「形状指数 gamma」「个体抵抗系数 kappa」四个参数。

── ⛔ 它与 A3（`sim/model.py`）已有的三条通道**不是同一个量** ──────────────
| A3 已有的 | 它是什么 | 与本文件的关系 |
|---|---|---|
| `cardiac_drift_fraction(hours,...)` | **心率**的漂移比例，驱动量是**体核温度** | 它是**输出/观测**（HR）的漂移；本文件是**决定因子本身**的漂移。⭐ 二者的**单位与量纲都不同**：HR 漂移是心率的一个无量纲分数，耐久性衰减是**成绩决定量的相对变化率（%）**。见 `law_L8_drift_is_not_durability()` |
| `damage_series(loads,...)` | **天尺度**的累积组织损伤 D | 它的时间单位是 **day**（训练块）；本文件的单位是**同一次课内的 min**。⛔ 不共用任何参数 |
| `glycogen_time_to_depletion(...)` | 燃料耗尽时刻（**悬崖**） | 它是**一个时刻**（归零），不是**一条轨迹**；本文件的输出是**连续退化率** |
| `impulse_response(loads,...)`（CTL/ATL） | **天尺度**训练负荷冲量响应 | 同上，时间尺度差 ~3 个数量级 |
| `ext/strength` 的 `re_durability_k` | 「**力量训练买到的** RE 耐久性增益」 | ⭐ 它是**干预→耐久性**的算子（本包的反面）；本文件建的是**耐久性本身**的量与轨迹。见 README §2.3 |

**只读复用**：本文件 `import model as M`（A3），**⛔ 不写 `sim/**` 下任何字节**。
本包**没有**把 DURA 接进 A3 的比赛时间方程 —— 那是一个 **A2/A3 的待并入项**，
被具名记为事实 D11（`a3_gap_durability_unwired`，tier=LIMIT，带 `self_retires_when`）。
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional, Sequence, Tuple

# ----------------------------------------------------------------------
# READ-ONLY reuse of A3's simulator.
# ----------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_SIM = os.path.normpath(os.path.join(_HERE, "..", "..", "sim"))
if _SIM not in sys.path:
    sys.path.insert(0, _SIM)

import model as M  # noqa: E402  (A3, read-only)


# ======================================================================
# 0. 名字普查（准则 24）—— 进任何域之前先**列出它的名字**
# ======================================================================
# 判据：grep 只在你**猜对了词**时有效；搜不到会被读成「不存在」。
# 故这张表是**先列出来的清单**，⛔ 不是 grep 搜出来的。
# kind: CTRL=控制量(可下) · OBS=观测量(只能测) · STATE=状态量 · DERIV=派生量
# proxy_of 非空 ⇒ 它是**代理量**，必须给 err_mode（它往哪个方向骗你）
@dataclass(frozen=True)
class V:
    sym: str
    cn: str
    unit: str
    kind: str
    group: str
    protocol: str
    proxy_of: str = ""
    err_mode: str = ""


DURABILITY_VOCAB: Tuple[V, ...] = (
    # ---------------- 腿（被跟踪的决定因子）----------------
    V("VO2peak", "峰值摄氧量(疲态测)", "mL·kg^-1·min^-1", "STATE", "腿",
      "**预先疲劳后**再做递增负荷试验，取 30 s 最高滑动均值（与安静态测的不是同一个数）"),
    V("sLT", "乳酸阈速度", "km·h^-1", "STATE", "腿",
      "预先疲劳后重测递增试验，插值取 LT 对应速度；或 30 min 计时后段配速"),
    V("sPeak", "递增试验最高速度", "km·h^-1", "STATE", "腿",
      "预先疲劳后递增试验达到的最高速度（EJSS 2026 报它是最**可重复**的耐久性指标）"),
    V("RE", "跑步经济性(疲态测)", "mL·kg^-1·km^-1", "STATE", "腿",
      "定速跑中每 15 min 采气，取单位距离氧耗；⭐ 注：文献里 RE 常记 mL·kg^-1·min^-1，"
      "两口径**必须换算**才能比"),
    V("FULT", "阈值利用率", "1", "STATE", "腿",
      "LT 处 V̇O2 占 V̇O2peak 的分数；疲惫时**上升**（因为分母塌了）"),
    V("CP", "临界功率", "W", "STATE", "腿",
      "预先疲劳后的 3-5 次力竭试验拟合（Jones 2024 用 2 h 重骑后的 3 min 全力量测）"),
    V("TT", "计时赛成绩", "1", "STATE", "腿",
      "长跑中每 60 min 插一次 12 min 上坡计时；⭐ 它是**结果腿**，⛔ 不是机制腿"),
    V("NM", "神经肌肉能力", "1", "STATE", "腿",
      "跑前跑后的等长蹲峰值力 / 反向纵跳功率（MSSE 2026 用）"),
    # ---------------- 耐久性本体 ----------------
    V("DURA", "耐久性(durability)", "%", "STATE", "本体",
      "长课前后测**同一指标**（RE / 阈值速度）的相对衰减率 —— ⚠ A2 已有此符号（`a2_ontology.py`）"),
    V("RES", "生理韧性(resilience)", "1", "STATE", "本体",
      "同 DURA 的英美文献叫法（Jones 2024 用 resilience，Maunder 2021 用 durability，"
      "⚠ 2026 有专文指出两者**应区分**：physiological vs performance durability）"),
    V("DURA_leg", "逐腿耐久性", "%", "DERIV", "本体",
      "DURA 按**腿**分解：RE / sLT / V̇O2peak / CP 各自的衰减率，⛔ 不许只报一个总量"),
    # ---------------- 轨迹参数（本模型新引入的可调量）----------------
    V("rho_leg", "衰减率(参考时长处)", "%", "CTRL", "轨迹",
      "在参考时长 t_ref（默认 90 min）处该腿的相对衰减率 —— ⭐ 本包的**锚点参数**"),
    V("t0_leg", "拐点(衰减起始时刻)", "min", "CTRL", "轨迹",
      "t <= t0 时衰减**恰好**为 0（分段，⛔ 不是 sigmoid 的渐近 0）；t0=0 ⇒ 无阈值"),
    V("gamma_leg", "轨迹形状指数", "1", "CTRL", "轨迹",
      "衰减 ∝ t^gamma：gamma=1 线性 · gamma>1 加速（凸）· gamma<1 减速（凹）"),
    V("kappa_leg", "个体抵抗系数", "1", "STATE", "轨迹",
      "衰减 = rho · kappa · (t/t_ref)^gamma；kappa 越小越**抗退化**。⭐ 必须**按腿**给"),
    V("t_ref_min", "参考时长", "min", "CTRL", "轨迹",
      "rho 的定义时点（协议参数，⛔ 不允许事后改 —— 见 `--meta`）"),
    V("dec_cap_pct", "衰减上限", "%", "CTRL", "轨迹",
      "结构护栏：衰减不得达到会让决定因子归零的值（护栏是否咬住由 law L7 双向证）"),
    # ---------------- κ 的驱动量（可测的个体特征）----------------
    V("vo2_ref_fit", "参照 V̇O2max(高体能组)", "mL·kg^-1·min^-1", "CTRL", "个体",
      "ε 映射的参照点（SMSS 2026 队列的 63.1）"),
    V("lr_weekly_max", "周最长跑", "min", "CTRL", "个体",
      "一周内最长单次跑时长（MSSE 2026 用 >=90 min / <70 min 分组）"),
    V("sex", "性别", "1", "CTRL", "个体",
      "⭐ 文献实测：**女**的 TT 退化小得多（3 h 处 −1% vs −10%）而 **RE 退化男女相同**"),
    # ---------------- 测量学（决定哪条腿**测得出**）----------------
    V("ICC_leg", "组内相关系数(该腿)", "1", "OBS", "测量学",
      "同一受试重复同一次耐久性测试，变化量的 ICC（EJSS 2026 / SMSS 2025）"),
    V("TE_leg", "典型误差(该腿变化量)", "%", "OBS", "测量学",
      "变化量的典型误差 TE% —— 它给出**最小可测变化**的下限"),
    V("ident_leg", "该腿可识别性", "1", "DERIV", "测量学",
      "ident = |模型预测该腿的变化| > TE：⛔ 小于噪声的预测**不可被个体化拟合**"),
    # ---------------- 协议 / 剂量 ----------------
    V("t_run", "持续跑时长", "min", "CTRL", "协议",
      "预先疲劳跑的时长（90 / 120 / 180 min 是文献三大档）"),
    V("i_domain", "强度域", "1", "CTRL", "协议",
      "moderate（< LT1）/ heavy（LT1–LT2 之间，10% Delta）/ 阈值速度 sLT 定速"),
    V("pre_fatigue", "预疲劳协议", "1", "CTRL", "协议",
      "⭐ 耐久性**只在疲态下测**；安静态测的 RE/阈值 ⛔ 不是耐久性"),
    # ---------------- 机制代理（⛔ 本包**不**重建，只记账）----------------
    V("HR_drift", "心率漂移", "%", "OBS", "机制代理",
      "定负荷跑中心率上升的比例", proxy_of="V̇O2peak/RE",
      err_mode="⭐ **唯一的、单向的**代理：A3 已实现（`cardiac_drift_fraction`，驱动量=体核温度）。"
               "它测的是**心率**，⛔ 不是决定因子；把 HR 漂移读成耐久性 = 拿输出当机制"),
    V("BLa_drift", "血乳酸漂移", "mmol·L^-1", "OBS", "机制代理",
      "定速跑中 BLa 的变化", proxy_of="i_domain",
      err_mode="**双向**：>60 min 后 BLa 的 CV 显著变差（SMSS 2025 报 time effect p=0.01）"
               "⇒ 它既可能因糖酵解通量升高而升，也可能因糖原耗竭而**降**"),
    V("RPE_drift", "主观用力漂移", "1", "OBS", "机制代理",
      "定速跑中 RPE 上升", proxy_of="TT",
      err_mode="主观；与客观腿的相关弱；⭐ 但它恰是「撞墙」心理生理框架的承重腿（JFMK 2026）"),
    V("core_T", "体核温度", "degC", "OBS", "机制代理",
      "直肠/胶囊温", proxy_of="HR_drift",
      err_mode="滞后于肌温；A3 的漂移模型以它作驱动量"),
)

VOCAB_REQUIRED_GROUPS = ("腿", "本体", "轨迹", "个体", "测量学", "协议", "机制代理")

# ----------------------------------------------------------------------
# PUB —— **文献里读到的数**（本轮全部一手核过；见 PUB_SRC 的逐条出处）
# ----------------------------------------------------------------------
# ⚠ 为什么把它们做成**一个可注入的字典**而不是硬编码在断言里：
#   否则「模型复现了文献值」这条断言**无法被喂靶**（准则 10：喂不红的判据没有区分力）。
#   ⭐ 纪律：`rho_*`/`gamma_*` 是**模型自己的参数**（另立字面量），PUB 是**观测**。
#   ⛔ 二者不许互相赋值 —— 一赋值，「复现」就变成同义反复。
PUB: Dict[str, float] = {
    # SMSS 70076（同一研究内的 90/120 两点）
    "smss_vo2_ref": 63.1,
    "re_90": 4.2, "re_120": 5.8,
    "re_abs_15": 215.0, "re_abs_120": 228.0,      # 全文逐字核过
    "vo2_90": 3.1, "vo2_120": 7.1,
    "slt_fresh": 14.0, "slt_90": 13.5, "slt_120": 13.0,
    "fult_90": 2.8, "fult_120": 4.9,              # FU_LT 疲惫时**上升**
    "fult_abs_pre": 79.3, "fult_abs_90": 85.6, "fult_abs_120": 90.6,
    # MSSE 3840（按成绩配对的 SDT/LDT）
    "re_sdt_90": 6.0, "re_ldt_90": 3.1,
    "msse_vo2_ldt": 56.6, "msse_vo2_sdt": 58.9,
    "msse_lr_ldt": 100.0, "msse_lr_sdt": 65.0,
    # SMS 70299（按成绩配对的 11 女 / 11 男，3 h）
    "tt_male_180": 10.0, "tt_female_180": 1.0,
    # EJSC 70073（2024 伦敦马拉松队列）
    "london_vo2_fresh": 56.7, "london_vo2_post90": 53.4,
    "london_slt_fresh": 12.8, "london_slt_post90": 12.1,
    "london_re_90": 0.0,                          # 'RE ... unchanged (p > 0.05)'
    # Jones 2024（2 h 骑行后 CP）
    "jones_cp_mean": 10.0, "jones_cp_min": 1.0, "jones_cp_max": 32.0,
    # 测量学（EJSC 70178 / SMS 70080）
    "ejsc_te_lo": 3.5, "ejsc_te_hi": 4.6,         # ⚠ 单位未声明 ⇒ 两种读法
    "sms_te_pct_re_lo": 0.7, "sms_te_pct_re_hi": 1.4,   # 明写 '%'
    "ejsc_icc_speak": 0.81, "ejsc_te_speak": 1.8,
    # A2/A3 现状（D11 的缺口计数）
    "a2_dura_count": 1.0, "a2_all_q": 112.0, "a2_sim_implemented": 13.0,
    "a3_dura_count": 0.0,
}


# ⛔ A2 已经有这些符号（本包**沿用**，⛔ 不新建）：DURA / RE / vLT2 / LT1 / LT2 /
#    VO2max_rel / VO2max_abs / vVO2max / p_perf / CP / W_prime / TSS / ATL / CTL / ACWR
# ⭐ 本包**要 A2 新加**的符号写在 README §VOCAB 的 diff 表里（⛔ 本文件不改 A2）。
A2_ALREADY = ("DURA", "RE", "vLT2", "LT1", "LT2", "VO2max_rel", "VO2max_abs",
              "vVO2max", "p_perf", "CP", "W_prime", "TSS", "ATL", "CTL", "ACWR")


# ======================================================================
# 1. 腿登记表 —— 「腿」= 被跟踪的那一个决定因子
#    每条腿自带**测量学**字段（ICC / TE），因为「测得出吗」是**逐腿**不同的：
#    文献实测 RE 的 ICC 0.96-0.99，而 V̇O2peak 的**变化量** ICC 只有 0.07-0.36。
# ======================================================================
PUB_MAUNDER = ("Maunder 2021 Sports Med doi:10.1007/s40279-021-01459-0 "
               "(durability 的正式定义：'the ability to resist the deterioration of "
               "physiological ... during prolonged exercise')")
PUB_JONES = ("Jones 2024 J Physiol doi:10.1113/JP284205 (pmid 37606604; 逐字: "
             "'the \"critical power\" (CP) ... may fall by an average of 10% following "
             "2 h of heavy intensity cycle exercise.  Even more striking is that the "
             "extent of this deterioration displays appreciable inter-individual "
             "variability, with changes in CP ranging from <1% to ~32%')")
PUB_SMS70076 = ("Scand J Med Sci Sports 2025 doi:10.1111/sms.70076 (pmid 40375575; "
                "n=14 训练有素男马拉松选手，V̇O2max 63.1+-5.8，马拉松 2:46:58；"
                "定速 10% Delta(LT1,LT2) 跑 90 / 120 min 后重测。逐字: "
                "'RE (mL·kg-1·km-1) deteriorated more linearly with time (by 4.2% "
                "[post-90] and 5.8% [post-120], p < 0.001)' ; "
                "'V̇O2peak decreased in an increasingly nonlinear manner, subtly at 90 min, "
                "but more markedly after 120 min (by -3.1% and -7.1%)' ; "
                "'sLT also showed a nonlinear decrease, from 14.0 to 13.5 (p = 0.01 "
                "post-90), to 13.0 km·h-1 (p < 0.001 post-120)' ; "
                "'RE ... reaching +5.8% +- 1.9% (228 +- 13 mL·kg-1·km-1, p < 0.001) "
                "compared to 15 min' 与 '15 min (215 +- 12 mL·kg-1·km-1)')")
PUB_MSSE3840 = ("Med Sci Sports Exerc 2026 doi:10.1249/MSS.0000000000003840 "
                "(pmid 40878015; 13+13 男跑者**按 10 km 成绩配对**: 39:10 vs 39:00, "
                "V̇O2max 56.6 vs 58.9；90 min 阈值跑。逐字: 'Changes in RE occurred "
                "earlier and were larger for SDT than LDT, reaching +6.0% versus +3.1% "
                "at 90 min, respectively (P < 0.001)' ; 'correlations were found between "
                "RE durability and the weekly longest run (r = -0.67; P < 0.001) and "
                "training volume (r = -0.48; P = 0.038)')")
PUB_EJSC70073 = ("Eur J Sport Sci 2025 doi:10.1002/ejsc.70073 (pmid 41128270; "
                 "2024 伦敦马拉松 n=18 参赛者，11 男，年龄 41+-12，完赛 3:17+-0:32；"
                 "sLT 定速跑 90 min 前后重测。逐字: 'Reductions in V̇O2peak (PRE: "
                 "56.7 +- 7.2 vs. POST: 53.4 +- 6.3 mL·kg-1·min-1, p < 0.001) and sLT "
                 "(PRE: 12.8 +- 2.0 vs. POST: 12.1 +- 2.2 km·h-1, p < 0.001) were "
                 "evident, but RE and FULT were unchanged (both p > 0.05)' ; "
                 "'The percentage change in sLT between POST and PRE (r = 0.680, "
                 "p < 0.01) was significantly associated with marathon performance')")
PUB_SMS70299 = ("Scand J Med Sci Sports 2026 doi:10.1111/sms.70299 (pmid 42104864; "
                "11 女 + 11 男**按成绩配对**；180 min 定速跑，每 60 min 插 12 min "
                "上坡计时。逐字: 'Time-trial performance declined during the run, with "
                "females displaying smaller speed decrements than males after 3 h "
                "(-1 vs. -10%, p < 0.01)' ; 'whereas running economy deteriorated "
                "similarly between sexes' ; 'females showed greater resilience for maximal "
                "isometric knee extensor force, HR, and perceived exertion (p < 0.05)')")
PUB_EJSC70178 = ("Eur J Sport Sci 2026 doi:10.1002/ejsc.70178 (pmid 42050344; n=26 "
                 "训练有素跑者，两次相同的 ~2.5 h / ~89% VT1 耐久性测试，间隔 13 d。逐字: "
                 "'Change in maximal speed achieved in the incremental test (sPeak) was "
                 "the most reliable metric and showed good reliability (ICC: 0.81 and "
                 "TE: 1.8)' ; 'The drifts in running economy (RE) and the heart rate (HR) "
                 "had moderate to good reliability in the second half of the trial "
                 "(ICC: 0.52-0.80 and TE 1.7-2.4)' ; 'The changes in maximal oxygen "
                 "uptake (V̇O2max) and ventilatory thresholds (VTs) had poor reliability "
                 "(ICC: 0.07-0.36 and TE: 3.5-4.6)')")
PUB_SMS70080 = ("Scand J Med Sci Sports 2025 doi:10.1111/sms.70080 (pmid 40421635; "
                "n=14 男马拉松选手 V̇O2max 63.1+-5.8，马拉松 2:47+-0:10；两次 90 min "
                "重强度跑。逐字: 'Both EC and OC demonstrated excellent reliability "
                "(ICCs 0.96-0.99; TEs 0.7%-1.4%; CVs 0.6%-1.2%) consistent across all "
                "time points (p > 0.15)' ; 'BLa became less reliable with run duration, "
                "especially after 60 min of exercise (time effect on BLa CV: p = 0.01)')")


PUB_SRC: Dict[str, str] = {
    "smss_vo2_ref": PUB_SMS70076, "re_90": PUB_SMS70076, "re_120": PUB_SMS70076,
    "re_abs_15": PUB_SMS70076 + " [全文 3.3 节逐字: '15 min (215 +- 12 mL·kg-1·km-1)' "
                                 "与 '228 +- 13 mL·kg-1·km-1']",
    "re_abs_120": PUB_SMS70076 + " [同上]",
    "vo2_90": PUB_SMS70076, "vo2_120": PUB_SMS70076,
    "slt_fresh": PUB_SMS70076, "slt_90": PUB_SMS70076, "slt_120": PUB_SMS70076,
    "fult_90": PUB_SMS70076, "fult_120": PUB_SMS70076,
    "fult_abs_pre": PUB_SMS70076 + " [全文逐字: 'FU_run increased with run duration from "
                                   "79.3% +- 4.5% (unfatigued) to 85.6% +- 4.7% (post 90) "
                                   "and 90.6 +- 6.5 % of VO2peak (post 120 min)']",
    "fult_abs_90": PUB_SMS70076 + " [同上]", "fult_abs_120": PUB_SMS70076 + " [同上]",
    "re_sdt_90": PUB_MSSE3840, "re_ldt_90": PUB_MSSE3840,
    "msse_vo2_ldt": PUB_MSSE3840, "msse_vo2_sdt": PUB_MSSE3840,
    "msse_lr_ldt": PUB_MSSE3840, "msse_lr_sdt": PUB_MSSE3840,
    "tt_male_180": PUB_SMS70299, "tt_female_180": PUB_SMS70299,
    "london_vo2_fresh": PUB_EJSC70073, "london_vo2_post90": PUB_EJSC70073,
    "london_slt_fresh": PUB_EJSC70073, "london_slt_post90": PUB_EJSC70073,
    "london_re_90": PUB_EJSC70073 + " [逐字 'RE and FULT were unchanged (both p > 0.05)'"
                                    " —— ⚠ **只有 p 值、没有点估计**，本包取 0.0 当名义值]",
    "jones_cp_mean": PUB_JONES, "jones_cp_min": PUB_JONES, "jones_cp_max": PUB_JONES,
    "ejsc_te_lo": PUB_EJSC70178, "ejsc_te_hi": PUB_EJSC70178,
    "sms_te_pct_re_lo": PUB_SMS70080, "sms_te_pct_re_hi": PUB_SMS70080,
    "ejsc_icc_speak": PUB_EJSC70178, "ejsc_te_speak": PUB_EJSC70178,
    "a2_dura_count": "a2_ontology.py:324 Quantity(\"DURA\", ...) —— 本轮**实测**（import a2_ontology 后 ALL_Q 内含 'DURA'）；⚠ 该值在 D11 里与**当场实测**对拍（declared_equals_measured 那条腿）",
    "a2_all_q": "a2_ontology.py ALL_Q（本轮实测 len(ALL_Q) = 112）",
    "a2_sim_implemented": "a2_ontology.py SIM_IMPLEMENTED（本轮实测 len = 13）",
    # ⚠ 本条是**声明的**值，D11 会当场**重测**并对拍。量具必须用**词元** `\bDURA\b`：
    #   忽略大小写的**子串** `dura` 在 sim/model.py 上命中 2 次，而那 2 次是英文单词
    #   "duration"（`:96` 与 `:435` 的注释）⇒ 用子串当量具会得出「A3 里有 2 处耐久性」的**假阳性**。
    "a3_dura_count": "sim/model.py 的 `\\bDURA\\b` 词元命中 = 0 次（本轮实测；⚠ 子串 `dura` 忽略大小写 = 2 次，全是英文单词 'duration' —— 那是**错的量具**）",
}


@dataclass(frozen=True)
class Leg:
    """一条**腿** = 一个被跟踪的决定因子。

    `icc_*` / `te_*_pct` 来自**独立于衰减率**的重复测量研究（EJSC 70178 / SMS 70080）
    —— 它们决定「这条腿在这个时长上**测不测得出**」（事实 D8）。

    ⚠⚠ TE 用**区间**而不是单点：EJSC 70178 只写 'TE: 3.5-4.6'，⚠ **没有说那是 TE
    还是 TE%**（同一句里两个都提到了）。两种读法差 1.58 倍。故本包把 TE 记成
    `[te_lo_pct, te_hi_pct]`，并把 `identifiable` 做成**三值**：
        > te_hi ⇒ True · < te_lo ⇒ False · 落在带内 ⇒ **None（判不了）**
    ⛔ 「判不了」⛔ 不许写成 False（本仓纪律）。
    `nan` 表示**本轮未取得** ⇒ 一律 None。
    """
    key: str
    cn: str
    unit: str
    icc_lo: float       # 变化量的 ICC，下界（nan = 未取得）
    icc_hi: float       # 变化量的 ICC，上界
    te_lo_pct: float    # 变化量的 TE，**最有利（最小）**读法（%）
    te_hi_pct: float    # 变化量的 TE，**最不利（最大）**读法（%）
    te_src: str
    rho_pct: float      # 参考时长处的衰减率（%）；<0 ⇒ 该腿疲惫时**上升**
    gamma: float        # 形状指数
    gamma_src: str
    rho_src: str


LEGS: Dict[str, Leg] = {
    "RE": Leg(
        key="RE", cn="跑步经济性(疲态)", unit="mL·kg^-1·km^-1",
        icc_lo=0.52, icc_hi=0.99, te_lo_pct=0.70, te_hi_pct=1.40,
        te_src=PUB_SMS70080 + "  [逐字 'TEs 0.7%-1.4%' —— ⭐ 这是唯一**明写 %** 的 TE，"
               "故 RE 是六条腿里唯一 TE 带**窄且无歧义**的] 与 "
               + PUB_EJSC70178 + "  [RE drift ICC 0.52-0.80, TE 1.7-2.4（单位读法）]",
        rho_pct=4.2, gamma=1.0,
        rho_src=PUB_SMS70076 + "  [rho 取 90 min 的 +4.2% 作锚点]",
        gamma_src="⭐ **模型设计值 gamma_RE = 1.0**：SMSS 70076 逐字 'RE ... deteriorated "
                  "more linearly with time' ⇒ 本模型把「RE 线性退化」当成一条**结构断言**，"
                  "⛔ 不是拟合出来的（故 120 min 那条腿是**样本外**预测，见 D1）"),
    "sLT": Leg(
        key="sLT", cn="乳酸阈速度(疲态)", unit="km·h^-1",
        icc_lo=0.07, icc_hi=0.36, te_lo_pct=3.50, te_hi_pct=35.94,
        te_src=PUB_EJSC70178 + "  [VTs 的 TE 写 '3.5-4.6'，⚠ **单位未声明**：百分点读法 "
               "3.5-4.6；单位读法 3.5/12.8=27.34%、4.6/12.8=35.94% ⇒ 带 = 并集 "
               "[3.50, 35.94]，**跨 10 倍**⇒ sLT 在 90 min 处**判不了**（见 D8）]",
        rho_pct=3.571429, gamma=2.409470,
        rho_src=PUB_SMS70076 + "  [由 14.0 -> 13.5 km·h-1 算得 -3.571429%]",
        gamma_src=PUB_SMS70076 + "  [由 90/120 对 (3.571429 -> 7.142857) 解得 —— **CALIB**，"
                  "该数被用来解 gamma，⛔ 不算独立证据]"),
    "VO2peak": Leg(
        key="VO2peak", cn="峰值摄氧量(疲态)", unit="mL·kg^-1·min^-1",
        icc_lo=0.07, icc_hi=0.36, te_lo_pct=3.50, te_hi_pct=7.290016,
        te_src=PUB_EJSC70178 + "  [TE 写 '3.5-4.6'，单位未声明：百分点读法 3.5-4.6；"
               "单位读法 3.5/63.1=5.546751%、4.6/63.1=7.290016% ⇒ 并集 [3.50, 7.290016]]",
        rho_pct=3.1, gamma=2.880585,
        rho_src=PUB_SMS70076 + "  [90 min 的 -3.1% 作锚点]",
        gamma_src=PUB_SMS70076 + "  [由 90/120 对 (3.1 -> 7.1) 解得 —— **CALIB**]"),
    "TT": Leg(
        key="TT", cn="计时赛成绩", unit="1",
        icc_lo=float("nan"), icc_hi=float("nan"),
        te_lo_pct=float("nan"), te_hi_pct=float("nan"),
        te_src="⛔ 本轮**未取得** TT 成绩变化量的 ICC/TE。⚠ EJSC 70178 的 sPeak "
               "('ICC 0.81 and TE 1.8') 是**另一个量**（递增试验最高速度），"
               "⛔ 本包**不借用**它来冒充 TT 的测量学 ⇒ TT 的 ident **一律不可判**",
        rho_pct=5.0, gamma=1.0,
        rho_src=PUB_SMS70299 + "  [由 3 h 处男 -10% 反解：gamma=1 时 rho@90 = 10/2 = 5.0 "
                "—— **CALIB**（该数被用来解 rho）]",
        gamma_src="⚠ PRED：TT 的形状指数**本轮未取得**文献值 ⇒ 取 1.0（线性）作为最简默认"),
    "FULT": Leg(
        key="FULT", cn="阈值利用率(FU_LT)", unit="1",
        icc_lo=float("nan"), icc_hi=float("nan"),
        te_lo_pct=float("nan"), te_hi_pct=float("nan"),
        te_src="⛔ 本轮**未取得** FU_LT 变化量的 ICC/TE（EJSC 70178 只报了 V̇O2max 与 VTs 一家）"
               "⇒ 它的 ident 腿在 D8 里记为**不可判**，⛔ 不许写成'不可识别'",
        rho_pct=-2.8, gamma=1.945258,
        rho_src=PUB_SMS70076 + "  [90 min 的 +2.8%（p=0.03）—— ⚠ FU_LT 疲惫时**上升**"
                "（分母 V̇O2peak 塌得比分子快）⇒ rho 为**负**]",
        gamma_src=PUB_SMS70076 + "  [由 90/120 对 (2.8 -> 4.9) 解得 gamma = "
                  "ln(4.9/2.8)/ln(4/3) = 1.945258 —— **CALIB**]"),
    "CP": Leg(
        key="CP", cn="临界功率", unit="W",
        icc_lo=float("nan"), icc_hi=float("nan"),
        te_lo_pct=float("nan"), te_hi_pct=float("nan"),
        te_src="⛔ 本轮**未取得** CP 变化量的 ICC/TE（Jones 2024 只给**个体离散**"
               "<1%..~32%，⛔ 那不是重复测量误差）⇒ ident 不可判",
        rho_pct=7.5, gamma=1.0,
        rho_src=PUB_JONES + "  [⭐ rho 由 **2 h 处的 10%** 折算到 t_ref=90：gamma=1 时 "
                "rho@90 = 10/(120/90) = 7.5 ⇒ decl(120) 恰好 = 10.0（由 L15 锁住）。"
                "⚠ 本包**不**把 Jones 的 10% 直接当成 90 min 处的值]",
        gamma_src="⚠ PRED：Jones 只给 2 h 一个时点 ⇒ 形状不可解，取 1.0"),
}

LEG_KEYS: Tuple[str, ...] = ("RE", "sLT", "VO2peak", "TT", "FULT", "CP")

# 绝对量参考点（只有 RE 有公开的绝对值对：215 -> 228）
DET0: Dict[str, float] = {"RE": 215.0, "sLT": 14.0, "VO2peak": 63.1, "TT": 100.0,
                          "FULT": 0.85, "CP": 250.0}


# ======================================================================
# 2. 轨迹核（本包唯一的方程）
# ======================================================================
#     S(t)      = 0                                     t <= t0
#               = ((t - t0)/(t_ref - t0))^gamma         t >  t0
#     decl(t)   = min( cap , rho * kappa(leg, ctx) * S(t) )            [%]
#     det(t)    = det0 * (1 + decl(t)/100)        ← RE 类：**耗氧成本**上升
#                 det0 * (1 - decl(t)/100)        ← 速度/容量类：**能力**下降
#
# ⛔ 为什么用**分段**（t<=t0 恰好为 0），而不是 sigmoid：sigmoid 没有真正的
#    零点，故**回答不了**「低于它无衰减」这个问题（准则 06）。
@dataclass
class DurabilityParams:
    """⭐ 每一个「本模型没有文献值」的常数都**住在这里** ——
       否则它既不能被喂靶、也就不能被证伪（一条不可喂靶的常数 = 一条不可证伪的断言）。"""
    base: M.Params = field(default_factory=M.Params)

    # ---- 轨迹（参数字典按腿展开，见 _leg_field）----
    t_ref_min: float = 90.0          # rho 的定义时点（_协议_参数，⛔ 不许事后改）
    t0_min: float = 0.0              # 拐点；0 ⇒ 无阈值
    gamma_scale: float = 1.0         # ⭐ 全局形状乘子（1.0 = 各腿用自己的 gamma）
    rho_scale: float = 1.0           # ⭐ 全局衰减率乘子（1.0 = 各腿用自己的 rho）
    dec_cap_pct: float = 95.0        # 结构护栏
    curve_mode: str = "power"        # power | linear  （linear ⇒ 强制 gamma=1）

    # ---- 个体抵抗系数 κ 的驱动量 ----
    # ⭐ 两个指数都是 CALIB（由两点解出）⇒ 各自带一条**校准恒等律**（L12/L13）锁住，
    #    防止有人（包括我）事后改了通道却忘了重解指数 —— ⚠ 我第一版就把 κlr 算成了
    #    1.532924，那等于**把 fitness 因子的贡献又记了一次**（见 README §6 发现 3）。
    kappa_vo2_exp: float = 5.890010293219779   # CALIB：ln(1.877453)/ln(1.112875)（跨队列，同腿同时长）
    kappa_lr_exp: float = 2.077540300220704    # CALIB：已扣掉 fitness 通道（⚠ 见 README §6 发现 3）
    kappa_sex_tt: float = 0.10       # PRED：女 TT 的 kappa（-1% vs -10% ⇒ 0.1）
    kappa_ref_vo2: float = 63.1      # 参照 V̇O2max（SMSS 队列）
    kappa_ref_lr: float = 100.0      # 参照周最长跑（min）
    kappa_single_leg: bool = False   # ⭐ 坏配置入口：把 κ 折叠成**跨腿共享**的一个标量

    # ---- 测量学 ----
    te_override_pct: Dict[str, float] = field(default_factory=dict)  # 逐腿覆盖 TE 带（同值 ⇒ 变窄）
    icc_override: Dict[str, float] = field(default_factory=dict)

    # ---- κ 的**跨个体离散度**（Jones 2024 实测：CP 变化 <1% .. ~32%，均值 10%）----
    kappa_spread_min: float = 0.10   # = 1%/10%
    kappa_spread_max: float = 3.20   # = 32%/10%

    # ---- 元（喂靶用）----
    leg_override: Dict[str, Dict] = field(default_factory=dict)  # 逐腿覆盖 Leg 字段
    unit_scale: float = 1.0          # ⭐ 单位不变性探针（喂 1000 = 换个单位表达）
    abs_add_units: float = 0.0       # ⭐ 坏输入：给决定因子加一个**绝对项** ⇒ 破坏单位不变性
    n_studies_re_band: int = 4       # ⚠ 保留 = 队列数分母（D9 报「4 个队列」时的分母）
    # ⭐ D11 的**被测对象**可替换 —— 于是 `self_retires_when`（「A3 接上耐久性后本事实会红」）
    #   从一句**承诺**变成一条**可执行**的输入：喂一个真的含 `DURA` 词元的源文件 ⇒ D11 必须红。
    a3_src_path: str = ""            # "" ⇒ 用真的 `sim/model.py`
    pub: Dict[str, float] = field(default_factory=lambda: dict(PUB))  # ⭐ 观测值（可注入）
    # ⭐ κ 跨腿**方向**的独立来源数：long-run（MSSE3840）/ sex（SMS70299）/ cohort（EJSC70073）
    n_kappa_directions: int = 3

    # --------------------------------------------------------------
    def leg(self, key: str) -> Leg:
        o = self.leg_override.get(key)
        return replace(LEGS[key], **o) if o else LEGS[key]

    def rho_pct(self, key: str) -> float:
        return self.leg(key).rho_pct * self.rho_scale

    def gamma(self, key: str) -> float:
        if self.curve_mode == "linear":
            return 1.0
        return self.leg(key).gamma * self.gamma_scale

    def te_band(self, key: str) -> Tuple[float, float]:
        return measurable_pct(key, self)


def shape(t_min: float, p: DurabilityParams, gamma: float) -> float:
    """S(t)：分段幂律。t <= t0 ⇒ **恰好** 0.0（bitwise，⛔ 不是 1e-12）。"""
    if t_min <= p.t0_min:
        return 0.0
    if p.t_ref_min <= p.t0_min:
        raise ValueError("shape: need t_ref_min > t0_min")
    return ((t_min - p.t0_min) / (p.t_ref_min - p.t0_min)) ** gamma


def kappa_channels(leg_key: str, ctx: "Ctx", p: DurabilityParams,
                   all_legs: bool = False) -> Dict[str, float]:
    """κ 的各通道因子。⭐ `all_legs=True` ⇒ **忽略腿的身份**（把性别因子也加到 RE 上）
    —— 这正是 D6 要证伪的坏配置。"""
    f: Dict[str, float] = {}
    if ctx.vo2 is not None:
        f["fitness"] = (p.kappa_ref_vo2 / ctx.vo2) ** p.kappa_vo2_exp
    if ctx.lr_min is not None:
        f["longrun"] = (p.kappa_ref_lr / ctx.lr_min) ** p.kappa_lr_exp
    if ctx.sex == "F":
        if all_legs or leg_key in ("TT", "NM"):
            f["sex"] = p.kappa_sex_tt
    return f


@dataclass
class Ctx:
    """一个**个体/队列**的可测特征（进入 κ）。⛔ 与轨迹参数分开：kappa 是**个体**的，
    rho/gamma 是**腿**的。"""
    name: str = "ref"
    vo2: Optional[float] = None
    lr_min: Optional[float] = None
    sex: str = "M"


CTX_REF = Ctx("smss-2026")                                   # 63.1 队列，未给 vo2 ⇒ 见 D4
CTX_HIGH = Ctx("smss-2026 (V̇O2max 63.1)", vo2=63.1)
CTX_LOW = Ctx("london-2024 (V̇O2peak 56.7)", vo2=56.7, sex="F")
CTX_LDT = Ctx("msse-2026 LDT (周最长跑 100 min)", vo2=56.6, lr_min=100.0)
CTX_SDT = Ctx("msse-2026 SDT (周最长跑 65 min)", vo2=58.9, lr_min=65.0)
CTX_F = Ctx("sms-70299 F", sex="F")
CTX_M = Ctx("sms-70299 M", sex="M")


def kappa(leg_key: str, ctx: "Ctx", p: DurabilityParams) -> float:
    ch = kappa_channels(leg_key, ctx, p, all_legs=p.kappa_single_leg)
    k = 1.0
    for v in ch.values():
        k *= v
    return k


def decline_pct(leg_key: str, t_min: float, ctx: "Ctx",
                p: DurabilityParams) -> float:
    """该腿在 t_min 处的相对衰减（%）。⭐ 单调不减于 t；t<=t0 ⇒ **恰好** 0。"""
    s = shape(t_min, p, p.gamma(leg_key))
    d = p.rho_pct(leg_key) * kappa(leg_key, ctx, p) * s
    return min(d, p.dec_cap_pct)


def det_at(leg_key: str, t_min: float, ctx: "Ctx", p: DurabilityParams,
           unit_scale: Optional[float] = None,
           abs_add: Optional[float] = None) -> float:
    """决定因子的**绝对值**（带单位）。

    ⭐ `unit_scale` 是「换一个单位表达同一个量」（例如 RE 用 mL·kg⁻¹·km⁻¹ 之外的
    口径）。**结构断言**：相对衰减与单位**无关** ⇒ det_at 之比在任意 unit_scale 下
    **逐位相同** —— 这只有在 `abs_add == 0` 时成立（D10 双向喂靶）。
    """
    us = p.unit_scale if unit_scale is None else unit_scale
    aa = p.abs_add_units if abs_add is None else abs_add
    sign = +1.0 if leg_key == "RE" else -1.0     # RE：成本上升；其余：能力下降
    return DET0[leg_key] * us * (1.0 + sign * decline_pct(leg_key, t_min, ctx, p) / 100.0) + aa


def measurable_pct(leg_key: str, p: DurabilityParams) -> Tuple[float, float]:
    """该腿的**最小可测变化带**（%）= TE 带 [lo, hi]。`nan` ⇒ 本轮未取得。"""
    if leg_key in p.te_override_pct:
        v = p.te_override_pct[leg_key]
        return (v, v)
    L = p.leg(leg_key)
    return (L.te_lo_pct, L.te_hi_pct)


def icc_band(leg_key: str, p: DurabilityParams) -> Tuple[float, float]:
    """该腿**变化量**的组内相关（ICC）带。`nan` ⇒ 本轮未取得。

    ⚠ ICC 与 TE 是**两个不同的测量学量**，⛔ 不许互相冒充：
      ICC 问「能不能分辨**个体之间**的差异」；TE 问「同一个体重复测一次差多少」。
      （本仓纪律：复合/伴生的量不能拿一个当另一个 —— 这里两者恰好来自同一篇文献，
       于是最容易被我混成一句「可靠性」搪塞过去。）
    """
    if leg_key in p.icc_override:
        v = p.icc_override[leg_key]
        return (v, v)
    L = p.leg(leg_key)
    return (L.icc_lo, L.icc_hi)


def _finite(x: float) -> bool:
    return x == x and x not in (float("inf"), float("-inf"))


def identifiable(leg_key: str, t_min: float, ctx: "Ctx",
                 p: DurabilityParams) -> Optional[bool]:
    """该腿在 t_min 处**个体可识别**吗？= |模型预测的变化| > TE。

    ⭐ **三值**（双向夹逼，准则 05）：
        |change| > te_hi  ⇒ True   （在**最不利**的 TE 读法下仍超过噪声）
        |change| < te_lo  ⇒ False  （在**最有利**的 TE 读法下仍够不着）
        落在带内         ⇒ None   （**判不了** —— ⛔ 不许写成 False）
    TE 未取得（nan）⇒ None。
    """
    lo, hi = measurable_pct(leg_key, p)
    if lo != lo or hi != hi:               # nan
        return None
    d = abs(decline_pct(leg_key, t_min, ctx, p))
    if d > hi:
        return True
    if d < lo:
        return False
    return None


def min_identifiable_minutes(leg_key: str, p: DurabilityParams,
                             te_pct: Optional[float] = None
                             ) -> Optional[Tuple[float, float]]:
    """反解：要让该腿的变化**恰好**超过 TE，最短要跑多久？

    ⭐ 它把「测得出吗」从一个**是/否**变成一个**时长**（可被实验直接证伪）。
    返回 **(t_at_te_hi, t_at_te_lo)**：前者最保守（TE 取最不利读法），后者最激进。
    ⚠ 若 te_lo 处解不出（rho <= te_lo）而 te_hi 处解得出，返回 (t_hi, nan)。
    """
    lo, hi = measurable_pct(leg_key, p)
    if te_pct is not None:
        lo = hi = te_pct
    if lo != lo or hi != hi:
        return None
    rho = abs(p.rho_pct(leg_key))
    g = p.gamma(leg_key)
    if rho <= 0 or g <= 0:
        return None

    def _solve(te: float) -> float:
        # ⚠ 可达性的上界是 **dec_cap_pct**（结构护栏），⛔ 不是 rho：
        #   gamma > 1 时衰减在窗内**无界增长**，rho 只是 t_ref 处的取值，不是渐近线。
        #   （我第一版按 rho 判，把 VO2peak 与 sLT 都误判成「永远够不着」。）
        if te >= p.dec_cap_pct:
            return float("nan")            # 衰减被护栏封死 ⇒ 该 TE 永远够不着
        return p.t0_min + (p.t_ref_min - p.t0_min) * (te / rho) ** (1.0 / g)

    return (_solve(hi), _solve(lo))


def kappa_span(p: DurabilityParams) -> float:
    return p.kappa_spread_max / p.kappa_spread_min


# ======================================================================
# 3. 轨迹律（⛔ 每一条都**能红** —— 见 run_durability.py --laws）
# ======================================================================
@dataclass
class LawResult:
    law: str
    ok: bool
    detail: str


def check_trajectory_laws(p: Optional[DurabilityParams] = None,
                          ldt: Optional[Sequence[float]] = None) -> List[LawResult]:
    p = p or DurabilityParams()
    dt = list(ldt) if ldt is not None else [0.0, 15.0, 30.0, 60.0, 90.0, 120.0, 180.0]
    out: List[LawResult] = []

    def _k(ok, law, detail):
        out.append(LawResult(law, bool(ok), detail))

    # ---- L1 单调性：**变化量的大小** |decline| 对 t 逐点不减（每一条腿）----
    #   ⚠ FULT 的 rho < 0（疲惫时**上升**）⇒ 带符号的 decline 会随 t 递减。
    #   故本律断言的是 |decline| —— 且「FULT 的 rho 为负」由 L11 单独断言，⛔ 不靠失明兜底。
    bad = []
    for k in LEG_KEYS:
        v = [abs(decline_pct(k, t, CTX_HIGH, p)) for t in dt]
        if any(v[i + 1] < v[i] - 1e-12 for i in range(len(v) - 1)):
            bad.append(k)
    _k(not bad, "L1 |decline| monotone non-decreasing in t (per leg)",
       f"checked {len(LEG_KEYS)} legs x {len(dt)} time points; violations={bad}")

    # ---- L2 阈值恒等：t <= t0 ⇒ **逐位** 0 ----
    p2 = replace(p, t0_min=30.0)
    worst = max(abs(decline_pct(k, t, CTX_HIGH, p2)) for k in LEG_KEYS for t in (0.0, 30.0))
    _k(worst == 0.0, "L2 onset identity (t <= t0 ⇒ exactly 0.0, bitwise)",
       f"t0=30 min; max |decline| over t in {{0,30}} = {worst!r}  (must be exactly 0.0)")

    # ---- L3 参考点恒等：t == t_ref ⇒ decl == rho*kappa（恰好）----
    d3 = []
    for k in LEG_KEYS:
        want = p.rho_pct(k) * kappa(k, CTX_HIGH, p)
        got = decline_pct(k, p.t_ref_min, CTX_HIGH, p)
        d3.append(abs(got - want))
    _k(max(d3) < 1e-12, "L3 reference identity (decl(t_ref) == rho*kappa)",
       f"max |residual| = {max(d3):.3e}")

    # ---- L4 线性恒等：gamma=1 时 decl 与 t **成比例**（逐位）----
    p4 = replace(p, curve_mode="linear")
    a = decline_pct("RE", p4.t_ref_min, CTX_HIGH, p4)
    b = decline_pct("RE", 2 * p4.t_ref_min, CTX_HIGH, p4)
    _k(abs(b - 2 * a) < 1e-12, "L4 linear identity (gamma=1 ⇒ decl(t_ref*2) == 2*decl(t_ref))",
       f"decl(90)={a!r} decl(180)={b!r} residual={abs(b - 2 * a):.3e}")

    # ---- L5 κ 单调：kappa 更大 ⇒ 衰减**逐点不小于**、且在 t>=t_ref 处**严格更大** ----
    #   ⚠ t<=t0 两侧都恰好 0 ⇒ 那里只能是 >=，⛔ 不能是 >（写成 > 会让本律在好配置下也红）。
    p5 = replace(p, rho_scale=1.0)
    d_lo = [decline_pct("RE", t, CTX_LDT, p5) for t in dt]
    d_hi = [decline_pct("RE", t, CTX_SDT, p5) for t in dt]
    weak = all(h >= l for h, l in zip(d_hi, d_lo))
    strict = all(h > l for t, h, l in zip(dt, d_hi, d_lo) if t >= p5.t_ref_min)
    _k(weak and strict and kappa("RE", CTX_SDT, p5) > kappa("RE", CTX_LDT, p5),
       "L5 kappa monotone (higher kappa ⇒ >= pointwise, strictly > for t>=t_ref)",
       f"kappa LDT={kappa('RE', CTX_LDT, p5):.5f} < SDT={kappa('RE', CTX_SDT, p5):.5f}; "
       f"decl@90 {d_lo[4]:.4f} < {d_hi[4]:.4f}; pointwise>=:{weak} strict(t>=t_ref):{strict}")

    # ---- L6 形状序：gamma 越大 ⇒ 在 t>t_ref 处衰减越大、在 t<t_ref 处越小 ----
    up = decline_pct("VO2peak", 120.0, CTX_HIGH, p)
    lin = decline_pct("VO2peak", 120.0, CTX_HIGH, replace(p, curve_mode="linear"))
    lo = decline_pct("VO2peak",  60.0, CTX_HIGH, p)
    linlo = decline_pct("VO2peak", 60.0, CTX_HIGH, replace(p, curve_mode="linear"))
    _k(up > lin and lo < linlo,
       "L6 gamma crosses linear exactly at t_ref (gamma>1: below t_ref less, above more)",
       f"@120 gamma={up:.4f} vs lin={lin:.4f} ; @60 gamma={lo:.4f} vs lin={linlo:.4f}")

    # ---- L7 ⭐ 护栏**真的咬过吗**（双向：关掉它也要红）----
    #    ⚠ 判据（本仓纪律）：一条「guard respected」的断言若不喂坏样本，是恒真的。
    tcap = None
    for k in LEG_KEYS:
        for t in (60.0, 90.0, 120.0, 240.0, 600.0, 3000.0):
            if p.rho_pct(k) * kappa(k, CTX_SDT, p) * shape(t, p, p.gamma(k)) >= p.dec_cap_pct:
                tcap = (k, t)
                break
        if tcap:
            break
    inwin_uncapped = max(p.rho_pct(k) * kappa(k, CTX_SDT, p) * shape(120.0, p, p.gamma(k))
                         for k in LEG_KEYS)
    binds = tcap is not None
    _k(binds and inwin_uncapped < p.dec_cap_pct,
       "L7 rail REALLY BINDS beyond the fit window, and does NOT bind inside it",
       f"first cap hit at {tcap}; max uncapped decline @120 min = {inwin_uncapped:.2f}% "
       f"< cap {p.dec_cap_pct}%  ⇒ 护栏在拟合窗内**不咬**，⛔ 它没有在替模型打工")

    # ---- L8 ⭐ 单位不变性（逐位）----
    r1 = det_at("RE", 120.0, CTX_HIGH, p, unit_scale=1.0) / det_at("RE", 0.0, CTX_HIGH, p, unit_scale=1.0)
    r2 = det_at("RE", 120.0, CTX_HIGH, p, unit_scale=1000.0) / det_at("RE", 0.0, CTX_HIGH, p, unit_scale=1000.0)
    _k(r1 == r2, "L8 unit invariance (relative decline is dimensionless, bitwise)",
       f"ratio@scale1={r1!r} ratio@scale1000={r2!r} identical={r1 == r2}")

    # ---- L9 ⭐ 单腿 κ 坏了 ⇒ RE 的性别差**必须**出现（证明 D6 的判别子真在干活）----
    gap_ok = (decline_pct("RE", 180.0, CTX_F, p) - decline_pct("RE", 180.0, CTX_M, p))
    p9 = replace(p, kappa_single_leg=True)
    gap_bad = (decline_pct("RE", 180.0, CTX_F, p9) - decline_pct("RE", 180.0, CTX_M, p9))
    _k(gap_ok == 0.0 and gap_bad < 0.0,
       "L9 per-leg kappa is load-bearing (single-kappa config forces a RE sex gap)",
       f"per-leg: RE sex gap = {gap_ok!r} ; single-kappa: {gap_bad:.5f} "
       f"⇒ ⭐ 这一条把 D6 从「断言」变成「可喂靶的判别子」")

    # ---- L12/L13/L14 ⭐ **校准恒等律**：两个指数 + 一个性别系数是 CALIB 解出来的，
    #   故「观测比值 == 模型比值」必须**逐位**成立。⚠ 它们的作用是**回归锁**：
    #   若有人（包括我）事后改了某条通道却忘了重解指数，这三条会当场红。
    #   ⚠ 诚实声明：**恒等律本身不是证据**（它由构造保证），它的价值是**防漂移**。
    d_lon = (56.7 - 53.4) / 56.7 * 100.0
    obs_v = d_lon / 3.1
    mod_v = ((p.kappa_ref_vo2 / 56.7) / (p.kappa_ref_vo2 / 63.1)) ** p.kappa_vo2_exp
    _k(abs(mod_v - obs_v) < 1e-9,
       "L12 [CALIB lock] kappa_vo2_exp reproduces the cross-cohort decline ratio",
       f"observed lon/smss = {obs_v!r} ; model = {mod_v!r} ; residual = {abs(mod_v-obs_v):.3e}")

    obs_l = 6.0 / 3.1
    p12 = replace(p, kappa_lr_exp=p.kappa_lr_exp)
    kS = kappa("RE", CTX_SDT, p12)
    kL = kappa("RE", CTX_LDT, p12)
    _k(abs(kS / kL - obs_l) < 1e-9,
       "L13 [CALIB lock] kappa_lr_exp reproduces the SDT/LDT ratio AFTER the fitness "
       "channel is counted once",
       f"observed 6.0/3.1 = {obs_l!r} ; model kappa_SDT/kappa_LDT = {kS/kL!r} ; "
       f"residual = {abs(kS/kL-obs_l):.3e}  (⚠ 若把 kappa_lr_exp 写成 "
       f"{math.log(obs_l)/math.log(100.0/65.0):.6f}，就等于把 fitness 因子记两次 ⇒ 本条会红)")

    p13 = replace(p, kappa_sex_tt=p.kappa_sex_tt)
    dM = decline_pct("TT", 180.0, CTX_M, p13)
    dF = decline_pct("TT", 180.0, CTX_F, p13)
    _k(abs(dM - 10.0) < 1e-9 and abs(dF - 1.0) < 1e-9,
       "L14 [CALIB lock] TT leg reproduces male -10% and female -1% at 3 h",
       f"decline_TT(M) = {dM!r} (published 10) ; decline_TT(F) = {dF!r} (published 1)")

    # ---- L15 [CALIB lock] CP 腿在 **2 h** 处恰好 10%（Jones），且个体离散恰好 [1%, 32%] ----
    cp120 = decline_pct("CP", 120.0, CTX_HIGH, p)
    lo_cp = p.kappa_spread_min * cp120
    hi_cp = p.kappa_spread_max * cp120
    _k(abs(cp120 - 10.0) < 1e-9 and abs(lo_cp - 1.0) < 1e-9 and abs(hi_cp - 32.0) < 1e-9,
       "L15 [CALIB lock] CP leg reproduces Jones' 10% mean / <1%..32% individual range at 2 h",
       f"decline_CP(120) = {cp120!r} ; kappa span [{p.kappa_spread_min}, {p.kappa_spread_max}] "
       f"⇒ individual CP decline [{lo_cp!r}, {hi_cp!r}]  (Jones: mean 10, range <1..~32)")

    # ---- L11 ⭐ FULT 是**反向腿**：rho < 0（疲惫时**上升**）----
    #   ⛔ 不能只靠 L1 取绝对值把它吞掉 —— 那样「FULT 反向」这条**文献事实**就没人断言了。
    neg = [k for k in LEG_KEYS if p.rho_pct(k) < 0]
    _k(neg == ["FULT"],
       "L11 FULT is the reverse leg (exactly one leg has rho<0, and it is FULT)",
       f"legs with rho<0: {neg}  (FULT rho={p.rho_pct('FULT')}% ⇒ 疲惫时 FULT **上升**，"
       "因分母 V̇O2peak 塌得比分子快)")

    # ---- L10 ⛔ A3 的心率漂移**不是**耐久性（量纲/驱动量都不同）----
    hrs = [1.0, 2.0, 3.0]
    drift = [M.cardiac_drift_fraction(h) for h in hrs]
    dura = [decline_pct("RE", 60.0 * h, CTX_HIGH, p) for h in hrs]
    mono_d = all(drift[i + 1] > drift[i] for i in range(len(drift) - 1))
    # 结构性差别：漂移在 core_plateau_c 处**饱和**（体核温度封顶），耐久性不停
    sat = abs(drift[-1] - drift[-2]) < abs(drift[1] - drift[0])
    _k(mono_d and sat and dura[-1] > dura[-2],
       "L10 A3 cardiac_drift is NOT durability (saturates; different driver & unit)",
       f"drift(1,2,3h)={['%.5f' % x for x in drift]} (saturates at core plateau) vs "
       f"decline_RE={['%.4f' % x for x in dura]} (keeps growing)  ⇒ 两者⛔不是同一个量")

    return out
