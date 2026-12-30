"""
model_loadmon.py -- D1 负荷与强度分布的【控制侧】量 + D14 监测与数据 的算子与律

归属：docs/marathon/ext/load-monitor/**。⛔ 本目录**不写** docs/marathon/sim/**。
依赖：**只 import、只读复用** A3 的 `docs/marathon/sim/model.py`（`import model as M`）。
      ACWR(4 版) / EWMA / CTL-ATL-TSB 的积分器**已在 A3 里**（`acwr_rolling_coupled`
      / `acwr_rolling_uncoupled` / `acwr_ewma` / `ewma` / `impulse_response`）⇒ 本文件
      **只调用、不复制**。⛔ 本文件不复制 A3 的方程。

── 为什么 A2 需要这一层（控制侧 vs 观测侧）──────────────────────────────
A2 的 D1 有「跑量 6 量 + 强度 7 量」= 全是**外部负荷与强度分布**（运动员做了什么）。
缺的是**控制侧**：教练/运动员**能用它下决定**的那一组量 —— 练完多久之后、以什么口径，
把「做了多少」折算成「身体承受了多少」以及「该不该加/减」。这一层是

    (外部负荷, 强度分布)  --折算-->  内部负荷标量  --积分-->  状态(CTL/ATL/TSB)
                                                            --比值-->  比值型口径(ACWR/monotony/strain)

三种**可区分的折算口径**（每一族只换一个位置，故三族给出**可区分的预测**）：
  Ω_TRIMP : HR 加权（Banister 指数 / Edwards 区间 / Lucia 阈值）
  Ω_RPE   : 主观加权（sRPE = 时长 × RPE，Foster）
  Ω_SPIKE : 相对自己历史的比值（单次课尖峰 / 周 ACWR / monotony / strain）
⚠ 三族的**可区分性**不是修辞，是三条会红的断言（见 `check_operator_laws`）：
   在**同一次课**上 Ω_RPE 与 Ω_TRIMP 给出不同的 AU；Ω_SPIKE 在**单次课**上比 Ω_TRIMP
   敏感得多（M11）—— 故观测到「单次课尖峰告警而周 ACWR 不动」即排除「周 ACWR 足够」。

── 本文件第二个核心：口径必须**钉死**，且口径本身是控制量 ────────────────
用户/团队负责人逐字要求：⛔ **不许直接落一个 ACWR 数字了事**。故本文件把 ACWR 写成
**四条并行的口径**（coupled / uncoupled / EWMA / 单次课尖峰），且把「用哪条」记为
`LoadParams.acwr_caliber`（一个**控制量**，⛔ 不是常数）；每条口径的**数学耦合**性质
由 L8 逐条断言（见下）。⭐ 这条律是**无参数**的：它不是「ACWR 有效」，而是「coupled 与
uncoupled 的差**必然**由急性窗相对慢性的位置决定」—— 一个纯代数事实。

── 三条硬规矩（写在代码里，⛔ 不是写在文档里）──────────────────────────
1. `banister_weight` 在 ΔHR∈[0,1] 上女性 ≥ 男性（两条发表式 0.86e^1.67x 与 0.64e^1.92x
   的交点在 ΔHR=1.1815 **之外** —— 这不是假设，是两条式的性质）。
2. `acwr_pair` 的两条口径在**恒定量历史**上**同时**等于 1.0（L10）—— 删掉任一条的
   归一化，L10 立刻红。
3. `monotony` 在**正尺度**下不变（L6）。⇒ ⛔ 「monotony 高的周更危险」这句话**不含单位**；
   而 `strain` 含单位 ⇒ 阈值 6000 AU **不可搬运**（M7）。
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass, field, replace
from typing import Callable, Dict, List, Optional, Sequence, Tuple

# ----------------------------------------------------------------------
# READ-ONLY reuse of A3's simulator.  Nothing under sim/ is written here.
# ----------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_SIM = os.path.normpath(os.path.join(_HERE, "..", "..", "sim"))
if _SIM not in sys.path:
    sys.path.insert(0, _SIM)

import model as M  # noqa: E402  (A3, read-only)


# ======================================================================
# 0. 名字普查（准则 24）—— 进任何域之前先**列出它的名字**
# ======================================================================
# 判据：grep 只在你猜对了词时有效。故本表是**先列的清单**，⛔ 不是搜出来的。
# kind : CTRL=控制量(教练/运动员能下) · OBS=观测量(只能测) · DERIV=派生量 · CALIB=标定锚
# a2   : NEW=D1/D14 新增 · EXISTING=A2 已有 · PARTIAL=A2 有粗版、本包细化
# proxy_of : 非空 ⇒ 它是**代理量**，必须给 err_mode（哪个方向骗你）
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
    a2: str = "NEW"


LOADMON_VOCAB: Tuple[V, ...] = (
    # ---------------- 外部负荷（运动员做了什么）----------------
    V("duration_min", "单次课时长", "min", "CTRL", "外部负荷",
      "课表/计时（⛔ 起点与终点须钉：含热身?含缓和?）", a2="EXISTING"),
    V("distance_km", "单次课距离", "km", "CTRL", "外部负荷",
      "GPS/跑步机里程（GPS 在林荫/高楼段系统性低估）", a2="EXISTING"),
    V("elev_gain_m", "累计爬升", "m", "CTRL", "外部负荷",
      "气压高度计（⛔ 与 GPS 高程两个口径不可混）", a2="NEW"),
    V("surface", "路面类别", "1", "CTRL", "外部负荷",
      "记录类别：公路/田径场/越野/跑步机/草地", a2="NEW"),
    V("zones_min", "各心率区间时长向量", "min x 5", "CTRL", "外部负荷",
      "观测值按区间**归并**后的 5 维向量（Edwards/Lucia TRIMP 的输入）", a2="NEW"),
    V("hr_avg", "课均心率", "bpm", "OBS", "外部负荷",
      "胸带/光电腕表；⛔ 光电在间歇课上滞后", proxy_of="internal_load_au",
      err_mode="**滞后**：光电对 30 s 间歇的响应跟不上 ⇒ 把高强间歇读成中低强（单向低估）"),
    V("hr_max_obs", "实测最大心率", "bpm", "OBS", "外部负荷",
      "增量跑/比赛中的峰值（⛔ 需最大努力才有效）", proxy_of="HRmax",
      err_mode="没跑过最大努力的人拿到的是**下限**，不是 HRmax"),
    V("HRmax", "最大心率(口径)", "bpm", "CTRL", "外部负荷",
      "取 实测 / 220-age / Tanaka(208-0.7age) 三者之一 —— ⭐ **口径是控制量**"),
    V("HR_rest", "静息心率", "bpm", "OBS", "外部负荷",
      "晨起卧位（⛔ 与日间静息是两个口径）", proxy_of="HR_rest_true",
      err_mode="测量条件漂移（睡前/晨起/日间）可差 10 bpm ⇒ **双向**"),
    V("HRR_pct", "心率储备比", "1", "DERIV", "外部负荷",
      "(HR_ex - HR_rest)/(HRmax - HR_rest)；Banister TRIMP 的自变量", a2="NEW"),
    V("RPE_session", "课后 RPE", "1-10", "OBS", "外部负荷",
      "Borg CR10 单题，课后 30 min 内问（Foster 的 sRPE 口径）",
      proxy_of="internal_load_au",
      err_mode="受**期望/情绪/人群**影响；⛔ 与 %HRR 不可互换（不同轴上的量）"),

    # ---------------- 内部负荷（身体承受了多少）----------------
    V("TRIMP_banister", "Banister TRIMP", "AU", "DERIV", "内部负荷",
      "D x ΔHR x 0.64e^(1.92·ΔHR)（男）/0.86e^(1.67·ΔHR)（女）",
      a2="NEW"),
    V("TRIMP_edwards", "Edwards TRIMP", "AU", "DERIV", "内部负荷",
      "Σ(区间 i 分钟 x 权重 i)，权重 1..5 对应 50-100% HRmax", a2="NEW"),
    V("TRIMP_lucia", "Lucia TRIMP", "AU", "DERIV", "内部负荷",
      "以通气阈(VT)/呼吸补偿点(RCP)切 3 区（⛔ 需气体交换，日常不可得）", a2="NEW"),
    V("sRPE_load", "session-RPE 负荷", "AU", "DERIV", "内部负荷",
      "duration_min x RPE_session（Foster 1998/2001 的口径）", a2="NEW"),
    V("TSS", "TSS / rTSS", "AU", "DERIV", "内部负荷",
      "需 FTP/阈值配速在先（骑车/跑步两套）—— ⛔ 无量纲 AU，⛔ 与 TRIMP 不同轴", a2="NEW"),
    V("internal_load_au", "内部负荷(通用标量)", "AU", "DERIV", "内部负荷",
      "以上任一口径的**输出**；⛔ 换口径即换单位（故 6000 AU 阈值不可搬运，见 M7）",
      a2="PARTIAL"),

    # ---------------- 派生与口径 ----------------
    V("weekly_load", "周累计负荷", "AU", "DERIV", "派生与口径", "7 日盒式求和"),
    V("acute_load", "急性负荷", "AU", "DERIV", "派生与口径",
      "最近 acute_days 的日均（默认 7 日）"),
    V("chronic_load", "慢性负荷", "AU", "DERIV", "派生与口径",
      "最近 chronic_days 的日均（默认 28 日）"),
    V("ACWR_coupled", "ACWR(coupled)", "1", "DERIV", "派生与口径",
      "急性均 / 慢性均，⭐ **慢性窗含急性窗**（Lolli 2019 的数学耦合来源）", a2="NEW"),
    V("ACWR_uncoupled", "ACWR(uncoupled)", "1", "DERIV", "派生与口径",
      "急性均 / 慢性均，⭐ **慢性窗扣除急性窗**（Lolli 2019 建议口径）", a2="NEW"),
    V("ACWR_ewma", "ACWR(EWMA)", "1", "DERIV", "派生与口径",
      "EWMA_7 / EWMA_28，λ = 2/(N+1)（Williams 2017 的口径）", a2="NEW"),
    V("acwr_caliber", "ACWR 口径", "1", "CTRL", "派生与口径",
      "⭐ 类别：coupled / uncoupled / ewma / single_session_spike —— **口径是控制量**", a2="NEW"),
    V("monotony", "单调性(Foster)", "1", "DERIV", "派生与口径",
      "周内日均 / 周内标准差（Foster 1998）；⭐ 尺度不变（L6）", a2="NEW"),
    V("strain", "应变(Foster)", "AU", "DERIV", "派生与口径",
      "周累计负荷 x monotony（Foster 1998）；⭐ **含单位** ⇒ 阈值不可搬运（M7）", a2="NEW"),
    V("single_session_spike", "单次课尖峰比", "1", "DERIV", "派生与口径",
      "本课负荷 / 前 30 d 最长课的负荷（Frandsen 2025 的自变量）", a2="NEW"),
    V("CTL", "慢性训练负荷(fitness)", "AU", "DERIV", "派生与口径",
      "Banister 冲激-响应的一条指数腿，tau1（A3 的 M.impulse_response）", a2="PARTIAL"),
    V("ATL", "急性训练负荷(fatigue)", "AU", "DERIV", "派生与口径",
      "同上，tau2", a2="PARTIAL"),
    V("TSB", "训练压力平衡(form)", "AU", "DERIV", "派生与口径",
      "CTL_{t-1} - ATL_{t-1}（⛔ 用**前一日**，不是当日）", a2="PARTIAL"),
    V("tau1", "适应时间常数", "day", "CTRL", "派生与口径",
      "42 d（Coggan PMC 约定）—— ⚠ 无一手文献标定，是**约定**"),
    V("tau2", "疲劳时间常数", "day", "CTRL", "派生与口径",
      "12 d（同上）—— ⚠ 无一手文献标定"),
    V("acwr_window_acute", "ACWR 急性窗长", "day", "CTRL", "派生与口径",
      "7 d（⭐ 原文承认该窗是**任意取的**）"),
    V("acwr_window_chronic", "ACWR 慢性窗长", "day", "CTRL", "派生与口径",
      "28 d（同上）"),
    V("acwr_danger", "ACWR 危险阈", "1", "CTRL", "派生与口径",
      "1.5（Gabbett 2016 的 danger zone 下沿）"),
    V("monotony_flag", "monotony 告警阈", "1", "CTRL", "派生与口径",
      "2.0（Foster 1998 的切点）"),
    V("strain_flag", "strain 告警阈", "AU", "CTRL", "派生与口径",
      "~6000 AU（Foster 1998）⚠ 单位依赖 ⇒ 见 M7"),

    # ---------------- D14 主观监测 ----------------
    V("wellness_HI", "Hooper 健康指数", "1", "OBS", "主观监测",
      "4 题各 1-7 分求和（睡眠/疲劳/压力/酸痛），范围 4-28",
      proxy_of="readiness",
      err_mode="与客观指标**不相关**（Saw 2016: 56 研究）⇒ 把 HI 好转读成身体好转"),
    V("wellness_sleep", "健康问卷-睡眠项", "1-7", "OBS", "主观监测",
      "Hooper 1995 的单题（1=很安稳 … 7=很不稳）", proxy_of="sleep_quality",
      err_mode="**双向**：锚点是**感觉**不是**时长** —— 睡 9 h 仍觉没睡好（真低）与"
               "睡 5 h 但自觉还行（假高）两个方向都会出现"),
    V("wellness_fatigue", "健康问卷-疲劳项", "1-7", "OBS", "主观监测",
      "Hooper 1995 的单题（1=很精神 … 7=很累）"),
    V("wellness_stress", "健康问卷-压力项", "1-7", "OBS", "主观监测",
      "Hooper 1995 的单题（1=很放松 … 7=很紧张）"),
    V("wellness_soreness", "健康问卷-酸痛项", "1-7", "OBS", "主观监测",
      "Hooper 1995 的单题（1=活动自如 … 7=很酸痛）"),
    V("TQR", "总体恢复质量", "6-20", "OBS", "主观监测",
      "Kentta & Hassmen 1998 单题，锚点与 Borg RPE 6-20 对齐",
      proxy_of="readiness",
      err_mode="主观；⭐ 但 Saw 2016 实测它比多数**客观**量更灵敏 ⇒ 不是「因为主观所以更差」"),
    V("RPE_CR10", "Borg CR10 主观强度", "0-10", "OBS", "主观监测",
      "单题，⭐ RPE 10 + 会话长度（Foster 的 sRPE 双件套）"),
    V("mood_BRUMS", "情绪量表", "1", "OBS", "主观监测",
      "POMS/BRUMS 分量表（紧张/抑郁/愤怒/活力/疲劳/困惑）"),
    V("perceived_recovery", "自觉恢复度", "1-10", "OBS", "主观监测",
      "单题自评（⛔ 与 TQR 不可互换：锚点不同）"),

    # ---------------- D14 客观监测 ----------------
    V("HRV_lnRMSSD", "HRV 对数 RMSSD", "ln(ms)", "OBS", "客观监测",
      "晨起卧位 5 min（⛔ 时长不统一则不可比）",
      proxy_of="vagal_tone",
      err_mode="受**体位/呼吸频率/前一晚饮酒**影响 ⇒ 双向；对**训练**变化的信噪比低于自报量（Saw 2016）"),
    V("HRV_baseline", "HRV 滚动基线", "ln(ms)", "DERIV", "客观监测",
      "最近 7 d 滚动的均值（⭐ 窗长是口径，不是常数）"),
    V("HRV_CV", "HRV 变异系数", "1", "DERIV", "客观监测",
      "滚动窗内 SD/均值（⭐ 它是**噪声**指标，不是**疲劳**指标）"),
    V("HR_rest_am", "晨脉", "bpm", "OBS", "客观监测",
      "醒后卧位 1 min", proxy_of="HR_rest_true",
      err_mode="与 HRV 同步漂移时**看起来**一致；⛔ 与 HRV 的相关弱（Manresa-Rocamora 2021: SMD 0.04）"),
    V("sleep_dur", "睡眠时长(实测)", "h", "OBS", "客观监测",
      "体动记录/自报（⛔ 两口径不可混）", a2="EXISTING"),
    V("sleep_eff", "睡眠效率", "1", "OBS", "客观监测",
      "实测睡/卧床", a2="EXISTING"),
    V("sRPE_daily", "日内 sRPE 负荷", "AU", "DERIV", "客观监测",
      "同 sRPE_load（D1 与 D14 的**共用**量，⭐ 它不是两个量）", a2="NEW"),

    # ---------------- D14 数据质量 ----------------
    V("n_valid_days", "有效天数", "day", "DERIV", "数据质量",
      "通过字段校验的日数（⭐ 它是**所有比值量的分母**）"),
    V("missing_rate", "缺失率", "1", "DERIV", "数据质量",
      "缺失日 / 应有日"),
    V("adherence_rate", "依从率", "1", "DERIV", "数据质量",
      "按计划完成课次 / 计划课次（⭐ 与「训练负荷」是两个量）"),
    V("unit_consistency", "单位口径一致性", "1", "CTRL", "数据质量",
      "全表同一 AU 口径（⛔ 混口径会让 strain 阈值失效，见 M7）"),
    V("device_agreement", "设备一致性", "1", "OBS", "数据质量",
      "同一课两台设备的差（Bland-Altman）",
      proxy_of="measurement_truth",
      err_mode="两台都错成一样时**看起来**一致 ⇒ 一致性 ≠ 正确性"),
    V("ewma_warmup", "EWMA 起步偏差", "day", "DERIV", "数据质量",
      "冷启动（从 0 起）时 EWMA_7/EWMA_28 的比值 >1 的持续天数"),
)

VOCAB_REQUIRED_GROUPS = ("外部负荷", "内部负荷", "派生与口径",
                         "主观监测", "客观监测", "数据质量")

# ---- CTRL / OBS 两张注册表（团队负责人逐字要求「CTRL/OBS 注册表」）--------
CTRL: Tuple[V, ...] = tuple(v for v in LOADMON_VOCAB if v.kind == "CTRL")
OBS: Tuple[V, ...] = tuple(v for v in LOADMON_VOCAB if v.kind == "OBS")

# ⭐ 不变式（run_loadmon 会断言）：OBS 的每一个**代理量**都必须给 err_mode，
#   且 err_mode 里必须说清是**单向**还是**双向**骗人（准则 16 的判据形状）。
OBS_PROXY_MUST_HAVE_ERR = True


# ======================================================================
# 1. 折算算子族  Ω_TRIMP · Ω_RPE · Ω_SPIKE
# ======================================================================
# ---- Edwards 区间权重（classic 1..5，50-60/60-70/70-80/80-90/90-100 %HRmax）----
EDWARDS_WEIGHTS: Tuple[float, ...] = (1.0, 2.0, 3.0, 4.0, 5.0)


def banister_weight(dhr: float, sex: str = "M",
                    coef_m: Sequence[float] = (0.64, 1.92),
                    coef_f: Sequence[float] = (0.86, 1.67)) -> float:
    """Banister 的强度加权因子 y。

    男 y = 0.64·e^(1.92·ΔHR) ; 女 y = 0.86·e^(1.67·ΔHR)。
    ⛔ 把 sex 写死成 "M"（= 忽略性别）会让 L3 变红 —— 这是**有意的**。
    """
    a, b = (coef_f if sex.upper().startswith("F") else coef_m)
    return a * math.exp(b * dhr)


def banister_trimp(dur_min: float, dhr: float, sex: str = "M",
                   coef_m: Sequence[float] = (0.64, 1.92),
                   coef_f: Sequence[float] = (0.86, 1.67)) -> float:
    """TRIMP = duration x ΔHR x y(ΔHR)。Ω_TRIMP 的主算子。"""
    if dur_min < 0 or not 0.0 <= dhr <= 1.0:
        raise ValueError(f"banister_trimp: dur={dur_min} dhr={dhr} out of range")
    return dur_min * dhr * banister_weight(dhr, sex, coef_m, coef_f)


def edwards_trimp(zone_minutes: Sequence[float],
                  weights: Sequence[float] = EDWARDS_WEIGHTS) -> float:
    """Σ(区间分钟 x 区间权重)。⛔ 权重必须**严格递增**（L4 断言）。"""
    if len(zone_minutes) != len(weights):
        raise ValueError("edwards_trimp: zones and weights length mismatch")
    return float(sum(m * w for m, w in zip(zone_minutes, weights)))


def srpe_load(dur_min: float, rpe: float, mode: str = "product") -> float:
    """session-RPE 负荷 = 时长 x RPE（Foster）。Ω_RPE 的主算子。

    `mode` 只有两个合法值，⭐ 它存在的理由是让「本包识别出的**误读变体**」可被喂靶：
        "product"  正确读法（Foster 1998 的乘法）
        "sum"      ⛔ 误读：把两个轴的量**相加**（`dur_min + rpe`）—— 这会让 L5/M5 的
                   一次齐次性当场失效。⛔ 生产默认值恒为 "product"。
    """
    if dur_min < 0 or rpe < 0:
        raise ValueError("srpe_load: negative input")
    if mode == "product":
        return dur_min * rpe
    if mode == "sum":
        return dur_min + rpe
    raise ValueError(f"srpe_load: unknown mode {mode!r}")


def weekly_load(loads: Sequence[float]) -> float:
    return float(sum(loads))


def monotony(week: Sequence[float]) -> float:
    """Foster monotony = 周内日均 / 周内标准差（**样本** SD，n-1）。

    ⭐ 尺度不变（L6）。⭐ 全平的周 ⇒ SD=0 ⇒ +inf（**最大**单调性，故必然告警）。
    ⛔ 若改成总体 SD(n)，L6 仍成立 —— 但若乘上均值，L6 立刻红。
    """
    w = [float(x) for x in week]
    if len(w) < 2:
        raise ValueError("monotony: need >= 2 days")
    m = sum(w) / len(w)
    var = sum((x - m) ** 2 for x in w) / (len(w) - 1)
    sd = math.sqrt(var)
    if sd == 0.0:
        return float("inf") if m > 0 else 0.0
    return m / sd


def strain(week: Sequence[float]) -> float:
    """Foster strain = 周累计负荷 x monotony。⭐ 含单位 ⇒ 阈值不可搬运（M7）。"""
    return weekly_load(week) * monotony(week)


def acute_mean(loads: Sequence[float], acute: int = 7) -> Optional[float]:
    if len(loads) < acute or acute <= 0:
        return None
    return sum(loads[-acute:]) / acute


def chronic_excl_mean(loads: Sequence[float], acute: int = 7,
                      chronic: int = 28) -> Optional[float]:
    """慢性窗**扣除**急性窗的那一段的日均（uncoupled 的分母）。"""
    if len(loads) < chronic or chronic <= acute:
        return None
    seg = loads[-chronic:-acute]
    return sum(seg) / len(seg)


def acwr_pair(loads: Sequence[float], acute: int = 7,
              chronic: int = 28) -> Tuple[Optional[float], Optional[float]]:
    """(coupled, uncoupled) —— ⭐ **两条口径并排给出**，⛔ 不许只落一个数。

    落到 A3 的积分器上（read-only），⛔ 本文件不复制公式。
    """
    c = M.acwr_rolling_coupled(list(loads), acute, chronic)[-1] if loads else None
    u = M.acwr_rolling_uncoupled(list(loads), acute, chronic)[-1] if loads else None
    return (c, u)


def acwr_pair_calib(loads: Sequence[float], acute: int = 7, chronic: int = 28,
                    misreading: str = "none") -> Tuple[Optional[float], Optional[float]]:
    """(coupled, uncoupled)，⭐ 但允许按 `misreading` 落到**已识别的误读变体**上。

    `misreading` 是**探针**（⛔ 生产默认恒为 "none"）；它存在的唯一理由是让
    M8/M9 关于口径的断言**可被喂红**（准则 10：喂不红的判据 = 从未被证明会红的断言）。
        "none"        : 正确读法 —— 两条口径并排
        "swap"        : 把 (coupled, uncoupled) **标签互换**（口径标注错位）
        "no_uncouple" : 把 uncoupled 退化成 coupled（`chronic_excl_mean` 那一步被省掉）
        "sum_ratio"   : 用**和之比**代替**均之比** ⇒ 恒定量历史读出 0.25 而非 1.0
    """
    c, u = acwr_pair(loads, acute, chronic)
    if misreading == "none":
        return (c, u)
    if misreading == "swap":
        return (u, c)
    if misreading == "no_uncouple":
        return (c, c)
    if misreading == "sum_ratio":
        if len(loads) < chronic or chronic <= acute:
            return (None, None)
        a_sum = sum(loads[-acute:])
        ch_sum = sum(loads[-chronic:])
        ex_sum = sum(loads[-chronic:-acute])
        return (a_sum / ch_sum if ch_sum > 0 else None,
                a_sum / ex_sum if ex_sum > 0 else None)
    raise ValueError(f"acwr_pair_calib: unknown misreading {misreading!r}")


def acwr_ewma_last(loads: Sequence[float], acute: int = 7,
                   chronic: int = 28) -> Optional[float]:
    if not loads:
        return None
    return M.acwr_ewma(list(loads), acute, chronic)[-1]


def single_session_spike(session_load: float, prior_max_load: float) -> float:
    """本课负荷 / 前 30 d 最长课的负荷（Frandsen 2025 的自变量）。

    ⛔ 边界：prior_max_load <= 0 时**未定义** ⇒ 抛异常（⛔ 不许静默返回 1.0）。
    """
    if prior_max_load <= 0:
        raise ValueError("single_session_spike: prior_max <= 0 is undefined "
                         "(no history => no spike ratio; do NOT silently return 1.0)")
    return session_load / prior_max_load


def acwr_flags(series: Sequence[Optional[float]],
               threshold: float = 1.5) -> Tuple[float, int]:
    """落到 A3 的 acwr_flag_rate 上（read-only）。返回 (比例, 有效天数)。"""
    return M.acwr_flag_rate(list(series), threshold)


# ---- D14 的两个小工具（主观量表与统计判决）---------------------------
def hooper_index(items: Sequence[float], n_items: int = 4,
                 lo: int = 1, hi: int = 7) -> int:
    """Hooper 健康指数 = n 题在 [lo,hi] 上求和。⛔ 题数或量程不对 ⇒ 抛异常。"""
    if len(items) != n_items:
        raise ValueError(f"hooper_index: expected {n_items} items, got {len(items)}")
    for x in items:
        if not lo <= x <= hi:
            raise ValueError(f"hooper_index: item {x} outside [{lo},{hi}]")
    return int(sum(items))


def hooper_range(n_items: int = 4, lo: int = 1, hi: int = 7) -> Tuple[int, int]:
    return (int(n_items * lo), int(n_items * hi))


def tqr_ready(tqr: float, threshold: float = 13.0,
              tqr_min: float = 6.0, tqr_max: float = 20.0) -> bool:
    """TQR >= threshold 才认为「可以上新课」（Kentta & Hassmen 1998 的实用切点）。"""
    if not tqr_min <= tqr <= tqr_max:
        raise ValueError(f"tqr_ready: TQR {tqr} outside scale [{tqr_min},{tqr_max}]")
    return tqr >= threshold


def ci_excludes_zero(lo: float, hi: float) -> bool:
    """⭐ 「效应是否稳健」的**唯一**判据：CI 是否跨过 0。

    ⛔ 只看点估计（SMD=0.50 看着大）会把一个 CI 含 0 的效应读成有效应。
    """
    if lo > hi:
        raise ValueError("ci_excludes_zero: lo > hi")
    return lo > 0.0 or hi < 0.0


# ======================================================================
# 2. 可调量（⛔ 每一个「本模型没有文献值」的常数都必须住在这里）
# ======================================================================
@dataclass
class LoadParams:
    """A3 的 `Params` **+** 负荷监测面自己的可调量。

    ⛔ 设计约束（准则 10）：每个常数都住这里，否则它既不能被喂靶、也就不能被证伪。
    `base` 之外的每个字段都必须在 `facts_loadmon.BAD_INPUTS` 里至少出现一次
    （run_loadmon 的覆盖率闸会断言）。
    """
    base: M.Params = field(default_factory=M.Params)
    # ---- 口径（⭐ 全部是**控制量**，⛔ 不是常数）----
    acute_days: int = 7
    chronic_days: int = 28
    acwr_caliber: str = "coupled"      # coupled | uncoupled | ewma | single_session_spike
    acwr_danger: float = 1.5           # Gabbett 2016 danger zone 下沿
    acwr_band_low: float = 0.8
    acwr_band_high: float = 1.3
    acwr_monster: float = 2.0          # Gabbett 的 "monster" 上沿
    monotony_threshold: float = 2.0    # Foster 1998
    strain_threshold_au: float = 6000.0  # Foster 1998（⚠ 单位依赖）
    # ---- 权重表 ----
    edwards_weights: Tuple[float, ...] = EDWARDS_WEIGHTS
    banister_coef_m: Tuple[float, float] = (0.64, 1.92)
    banister_coef_f: Tuple[float, float] = (0.86, 1.67)
    # ---- D14 ----
    hooper_items: int = 4
    hooper_lo: int = 1
    hooper_hi: int = 7
    tqr_threshold: float = 13.0        # Kentta & Hassmen 的实用切点
    tqr_min: float = 6.0
    tqr_max: float = 20.0
    hrv_baseline_days: int = 7
    ir_fit_n_obs: int = 0              # ⭐ 本包对 tau 做过的**个体化拟合**的观测数（当前=0）
    subj_obj_r: float = 0.0            # ⭐ 本包声明的「主观 vs 客观」相关（Saw 2016 ⇒ ~0）
    # ---- 元（喂靶用）----
    # ⭐ 单位尺度探针：M7 把**同一份训练**按 load_scale 折算到另一套 AU 单位，
    #   用来展示 6000 AU 阈值跨单位的**不可搬运**性。生产默认 = 1000（= sRPE-AU 与
    #   TSS-AU 量级不同的一个具体化），⛔ 它不参与任何生产路径，只喂 M7。
    load_scale: float = 1000.0
    load_aggregation: str = "product"  # ⭐ product(AU=Foster 乘法) | sum(误读变体)
    acwr_misreading: str = "none"      # ⭐ none | swap | no_uncouple | sum_ratio
    warmup_fill: Optional[float] = None  # ⭐ 慢性窗未满时**填一个数**（误读变体）
    prov_reconciled: str = "record"    # ⭐ record | drop | collapse（外部名表差异的处置）
    hrv_ci_flip: bool = False          # ⭐ 用点估计而非 CI 判效应稳健（误读变体）
    tau_treated_as_calibrated: bool = False  # ⭐ 把 tau 当成已标定值（M13 的入口条件探针）
    prov_override: Dict[str, str] = field(default_factory=dict)  # 溯源**角色**覆盖


def load_params(**over) -> LoadParams:
    """给喂靶用的**逐字段**覆盖（⛔ 不改生产默认）。"""
    return replace(LoadParams(), **over)


# ======================================================================
# 3. 溯源登记簿 —— ⭐ CALIB 与 REPRO 在**数据结构上**分开
# ======================================================================
# 判据：一条「标定锚」被当成「复现期望」用，是**静默**的错 —— 它在文本里读起来一样正常。
#       故本表把每条发表值的**角色**落成一个字段，M12 会断言它没被改写。
@dataclass(frozen=True)
class Prov:
    key: str
    value: str            # 逐字记下的发表值
    role: str             # ANCHOR=标定锚(不承重) | EXPECT=复现期望(承重) | THRESH=阈值
    source: str
    reconciled: str = ""  # 空 = 已对拍 ; 非空 = 与外部名表的差异，**未和解**


PROV: Dict[str, Prov] = {
    "banister_y_male_dhr1": Prov("banister_y_male_dhr1", "0.64*e^1.92 = 4.3687", "ANCHOR",
                                 "Banister & Hamilton 1985 (经综述转述)"),
    "banister_y_female_dhr1": Prov("banister_y_female_dhr1", "0.86*e^1.67 = 4.5670", "ANCHOR",
                                   "Banister & Hamilton 1985 (经综述转述)"),
    "banister_worked_example": Prov("banister_worked_example",
                                    "90 min, HRmax 200, HRrest 60, HRavg 150 -> ~128 AU",
                                    "ANCHOR",
                                    "工作例(经教学源转述) ⚠ 该值**由同一闭式算出** ⇒ 循环"),
    "edwards_weights": Prov("edwards_weights", "1,2,3,4,5 (50-60..90-100 %HRmax)", "ANCHOR",
                            "Edwards 1993 (经综述转述)"),
    "foster_monotony_thr": Prov("foster_monotony_thr", "monotony > 2.0", "THRESH",
                                "Foster 1998 MSSE 30(7):1164-1168 doi:10.1097/00005768-199807000-00023"),
    "foster_strain_thr": Prov("foster_strain_thr", "strain ~ 6000 AU", "THRESH",
                              "Foster 1998 (同上) ⚠ 单位依赖"),
    "gabbett_sweet": Prov("gabbett_sweet", "ACWR 0.8-1.3 sweet spot", "THRESH",
                          "Gabbett 2016 BJSM 50(5):273-280 doi:10.1136/bjsports-2015-095788"),
    "gabbett_danger": Prov("gabbett_danger", "ACWR > 1.5 danger zone", "THRESH",
                           "Gabbett 2016 (同上)"),
    "maupin_or_2plus": Prov("maupin_or_2plus", "ACWR>2.0 OR=4.00", "ANCHOR",
                            "Maupin 2020 (系统综述)"),
    "maupin_or_13_20": Prov("maupin_or_13_20", "ACWR 1.30-2.00 OR=1.69", "ANCHOR",
                            "Maupin 2020 (同上)"),
    "maupin_or_08_13": Prov("maupin_or_08_13", "ACWR 0.80-1.30 OR=0.59", "ANCHOR",
                            "Maupin 2020 (同上)"),
    "maupin_rr_lt08": Prov("maupin_rr_lt08", "ACWR<0.8 RR=3.57 (95% CI 1.65-9.68)", "ANCHOR",
                           "Maupin 2020 (同上) ⭐ U 形的低端腿"),
    "frandsen_n": Prov("frandsen_n", "5205 runners / 588071 sessions / 1820 injured", "ANCHOR",
                       "Frandsen 2025 BJSM 59(17):1203-1210 doi:10.1136/bjsports-2024-109380",
                       reconciled="⚠ **未和解**：A2-DOMAINS-EXTERNAL-20261016.md §D1 逐字写 "
                                  "'Garmin-RUNSAFE 7605 人'，题录级来源为 5205 runners"
                                  "（588071 sessions）。二者相差 2400 —— ⛔ 本包**不**擅自"
                                  "改用哪个；记为未和解，待一手全文核。"),
    "frandsen_hrr_100": Prov("frandsen_hrr_100", "single-session spike >100% -> HRR 2.28 "
                                                 "(95% CI 1.50-3.48)", "ANCHOR",
                             "Frandsen 2025 (同上)"),
    "frandsen_hrr_10_30": Prov("frandsen_hrr_10_30", "spike >10-30% -> HRR 1.64 (1.31-2.05)",
                               "ANCHOR", "Frandsen 2025 (同上)"),
    "lolli_coupling_r": Prov("lolli_coupling_r", "coupled vs uncoupled spurious r ~ 0.5", "ANCHOR",
                             "Lolli 2019 BJSM 53(15):921-922 doi:10.1136/bjsports-2017-098110 "
                             "(PMID 29101104)"),
    "windt_gabbett_reply": Prov("windt_gabbett_reply",
                                "'Is it all for naught?' —— 承认 r~0.50 的虚假相关，"
                                "但仍为 ACWR 辩护", "ANCHOR",
                                "Windt & Gabbett 2019 BJSM 53(16):988 (题录级)"),
    "coyne_coupling_trivial": Prov("coyne_coupling_trivial",
                                   "coupled 与 uncoupled 之间 g=0.04-0.21（近乎可忽略）、"
                                   "r=.88-.99（近乎完全相同）⇒ 耦合的实际风险**低**", "ANCHOR",
                                   "Coyne 2019 IJSPP 14(10):1447-1454 doi:10.1123/ijspp.2018-0874"),
    "lolli_scaling_index": Prov("lolli_scaling_index",
                                "ACWR 是**不正确的标度指数** / 不必要的归一化", "ANCHOR",
                                "Lolli 2019 BJSM 53(24):1510-1512 (题录级，同一作者的第二篇)"),
    "williams_ewma_example": Prov("williams_ewma_example",
                                  "Menaspa 例：EWMA 给 1.25/1.41/1.55，滚动全给 1.43",
                                  "ANCHOR", "Williams 2017 BJSM 51(3):209-210 (题录级)"),
    "murray_ewma_sens": Prov("murray_ewma_sens", "EWMA 比滚动平均更灵敏", "ANCHOR",
                             "Murray 2017 BJSM 51(9):749-754 (题录级) ⚠ 常被误引为 Williams 2017"),
    "hrv_manresa_vagal": Prov("hrv_manresa_vagal", "HRV 引导 vs 预定：迷走 SMD=0.50 (0.09-0.91)",
                              "ANCHOR", "Manresa-Rocamora 2021 IJERPH 18(19):10299"),
    "hrv_manresa_perf": Prov("hrv_manresa_perf", "耐力表现 SMD=0.20 (-0.09-0.48)", "ANCHOR",
                             "Manresa-Rocamora 2021 (同上) ⭐ CI 含 0"),
    "hrv_manresa_hr": Prov("hrv_manresa_hr", "静息心率 SMD=0.04 (-0.34-0.43)", "ANCHOR",
                           "Manresa-Rocamora 2021 (同上)"),
    "hooper_items": Prov("hooper_items", "4 items x 1-7 Likert", "ANCHOR",
                         "Hooper 1995 MSSE 27:106-112 (题录级)"),
    "tqr_scale": Prov("tqr_scale", "TQR 6-20, 锚点对齐 Borg RPE", "ANCHOR",
                      "Kentta & Hassmen 1998 Sports Med 26(1):1-16 doi:10.2165/00007256-199826010-00001"),
    "tqr_practical": Prov("tqr_practical", "上课前 TQR >= 13-15", "THRESH",
                          "Kentta & Hassmen 1998 的实用转述 ⚠ 二手"),
    "saw_56": Prov("saw_56", "56 项研究：主观与客观**基本不相关**", "ANCHOR",
                   "Saw 2016 BJSM 50(5):281-291 doi:10.1136/bjsports-2015-094758"),
    "hellard_obs": Prov("hellard_obs", "4 参冲激-响应需 >60 观测才稳定", "ANCHOR",
                        "Hellard 2006 (经 PLoS ONE 2025 综述转述)"),
    "a2_ushape_high_leg": Prov("a2_ushape_high_leg",
                               "ACWR<0.8 与 >1.1 都高 (U 形)", "ANCHOR",
                               "docs/marathon/A2-DOMAINS-EXTERNAL-20261016.md §D1 "
                               "'极端马拉松样本见 U 形'",
                               reconciled="⚠ **未和解**：A2 §D1 逐字写 U 形的高端腿从 "
                                          "**>1.1** 起，而本包采用的 Maupin 2020 分带的"
                                          "高端起点是 **>1.30**（sweet spot 0.80-1.30）。"
                                          "两个数出自**不同的源**（A2 那行没有点名具体研究）"
                                          "⇒ ⛔ 本包不把 1.1 改成 1.3、也不反过来；"
                                          "记为未和解，待 A2 补出该行的具体出处后对拍。"),
}

# ⭐ 四条并行口径的**合法名**（⛔ 不是一个数：用户/团队负责人逐字要求口径必须钉死）
ACWR_CALIBERS: Tuple[str, ...] = ("coupled", "uncoupled", "ewma", "single_session_spike")

# ⭐ 角色**锁**：M12 会断言任何一格的 effective role 都等于这里登记的角色。
#   理由（准则：一个「已核过」的外观）：把一个 ANCHOR/THRESH **提升**成 EXPECT（= 让一条
#   不承重的标定值去承重）是**静默**的错 —— 改动后每一格的文本读起来都一样正常。
ROLE_LOCK: Dict[str, str] = {k: v.role for k, v in PROV.items()}
VALID_ROLES: Tuple[str, ...] = ("ANCHOR", "EXPECT", "THRESH")


# ======================================================================
# 4. 算子律（每条都必须能**被喂坏样本打红**）
# ======================================================================
@dataclass
class LawResult:
    law: str
    ok: bool
    detail: str


@dataclass
class Impl:
    """可注入的算子实现 —— ⭐ 存在的唯一理由：**拿已知坏样本喂算子律**。

    没有这一层，「算子律成立」就只是一句**从未被证明会红**的断言（准则 10 的入口那一半）。
    """
    banister_trimp: Callable = banister_trimp
    banister_weight: Callable = banister_weight
    edwards_trimp: Callable = edwards_trimp
    srpe_load: Callable = srpe_load
    monotony: Callable = monotony
    strain: Callable = strain
    acwr_pair: Callable = acwr_pair
    single_session_spike: Callable = single_session_spike


def _lr(law: str, ok: bool, detail: str) -> LawResult:
    return LawResult(law, ok, detail)


_FLAT_WEEK = (60.0, 60.0, 60.0, 60.0, 60.0, 60.0, 60.0)
_POLAR_WEEK = (120.0, 30.0, 120.0, 30.0, 120.0, 30.0, 0.0)
_STEADY = [60.0] * 28
_SPIKE = [60.0] * 27 + [180.0]


def check_operator_laws(impl: Optional[Impl] = None,
                        p: Optional[LoadParams] = None) -> List[LawResult]:
    """逐条断言算子律。⭐ 每条都**能被喂坏样本打红** —— 见 `BAD_IMPLS` / `--laws-selftest`。"""
    im = impl or Impl()
    p = p or LoadParams()
    out: List[LawResult] = []

    # ---- L1 : Ω_TRIMP 对**时长**严格递增（强度固定）----
    try:
        a = im.banister_trimp(60.0, 0.70)
        b = im.banister_trimp(90.0, 0.70)
        out.append(_lr("L1 banister strictly increasing in duration", b > a,
                       f"T(60,0.70)={a:.4f} < T(90,0.70)={b:.4f}"))
    except Exception as exc:                                    # noqa: BLE001
        out.append(_lr("L1 banister strictly increasing in duration", False, f"raised {exc!r}"))

    # ---- L2 : Ω_TRIMP 对**强度**严格递增（时长固定）----
    try:
        a = im.banister_trimp(60.0, 0.50)
        b = im.banister_trimp(60.0, 0.90)
        out.append(_lr("L2 banister strictly increasing in intensity", b > a,
                       f"T(60,0.50)={a:.4f} < T(60,0.90)={b:.4f}"))
    except Exception as exc:                                    # noqa: BLE001
        out.append(_lr("L2 banister strictly increasing in intensity", False, f"raised {exc!r}"))

    # ---- L3 : 女性加权 >= 男性加权 在 ΔHR∈[0,1] 上（交点 1.1815 在域外）----
    try:
        diffs = [im.banister_weight(x / 100.0, "F") - im.banister_weight(x / 100.0, "M")
                 for x in range(0, 101)]
        worst = min(diffs)
        best = max(diffs)
        # 交点闭式：ln(0.64/0.86)/(1.67-1.92)
        x_star = math.log(0.64 / 0.86) / (1.67 - 1.92)
        # ⭐ 双向夹逼（准则 05）：只断言 worst>=0 对「性别被忽略」(F≡M ⇒ worst=0) **失明**
        #    ⇒ 必须同时要求 best>0（两条式在域内**真的**分开过）。
        out.append(_lr("L3 female weight >= male weight, and strictly above somewhere, on dHR in [0,1]",
                       worst >= 0.0 and best > 0.0 and x_star > 1.0,
                       f"min(F-M) over [0,1] = {worst:.6f} ; max(F-M) = {best:.6f} ; "
                       f"crossing at dHR={x_star:.4f} (outside physiological range)"))
    except Exception as exc:                                    # noqa: BLE001
        out.append(_lr("L3 female weight >= male weight on dHR in [0,1]", False, f"raised {exc!r}"))

    # ---- L4 : Edwards 在「把 1 min 从低区搬到高区」下严格递增 ----
    try:
        base = [10.0, 10.0, 10.0, 10.0, 10.0]
        shifted = [9.0, 10.0, 10.0, 10.0, 11.0]
        a = im.edwards_trimp(base, p.edwards_weights)
        b = im.edwards_trimp(shifted, p.edwards_weights)
        w = list(p.edwards_weights)
        mono = all(w[i] < w[i + 1] for i in range(len(w) - 1))
        out.append(_lr("L4 edwards increasing under intensity redistribution", b > a and mono,
                       f"E(base)={a:.3f} < E(shifted)={b:.3f} ; weights strictly increasing={mono}"))
    except Exception as exc:                                    # noqa: BLE001
        out.append(_lr("L4 edwards increasing under intensity redistribution", False, f"raised {exc!r}"))

    # ---- L5 : Ω_RPE 一次齐次 + 零时长零负荷 ----
    try:
        z = im.srpe_load(0.0, 7.0)
        l1 = im.srpe_load(60.0, 7.0)
        l2 = im.srpe_load(120.0, 7.0)
        out.append(_lr("L5 srpe degree-1 homogeneous and zero at zero duration",
                       z == 0.0 and abs(l2 - 2.0 * l1) < 1e-9,
                       f"L(0,7)={z} ; L(120,7)={l2:.3f} == 2*L(60,7)={2*l1:.3f}"))
    except Exception as exc:                                    # noqa: BLE001
        out.append(_lr("L5 srpe degree-1 homogeneous and zero at zero duration", False, f"raised {exc!r}"))

    # ---- L6 : monotony 在正尺度下不变 ----
    try:
        m1 = im.monotony(_POLAR_WEEK)
        m2 = im.monotony([7.0 * x for x in _POLAR_WEEK])
        out.append(_lr("L6 monotony is scale-invariant", abs(m1 - m2) < 1e-9,
                       f"mon(week)={m1:.6f} == mon(7x week)={m2:.6f}"))
    except Exception as exc:                                    # noqa: BLE001
        out.append(_lr("L6 monotony is scale-invariant", False, f"raised {exc!r}"))

    # ---- L7 : strain 对负荷尺度一次齐次 ----
    try:
        s1 = im.strain(_POLAR_WEEK)
        s2 = im.strain([3.0 * x for x in _POLAR_WEEK])
        out.append(_lr("L7 strain is degree-1 homogeneous in load", abs(s2 - 3.0 * s1) < 1e-6,
                       f"strain(3x week)={s2:.4f} == 3*strain(week)={3*s1:.4f}"))
    except Exception as exc:                                    # noqa: BLE001
        out.append(_lr("L7 strain is degree-1 homogeneous in load", False, f"raised {exc!r}"))

    # ---- L8 : ACWR 数学耦合的**符号律**（无参数，纯代数）----
    #   sign(coupled - uncoupled) == sign(chronic_excl_mean - acute_mean)
    try:
        bad = []
        for loads in (_STEADY, _SPIKE, [60.0] * 21 + [10.0] * 7, [40.0 + i for i in range(28)]):
            c, u = im.acwr_pair(loads, p.acute_days, p.chronic_days)
            am = acute_mean(loads, p.acute_days)
            bm = chronic_excl_mean(loads, p.acute_days, p.chronic_days)
            lhs = 0 if abs(c - u) < 1e-12 else (1 if c > u else -1)
            rhs = 0 if abs(bm - am) < 1e-12 else (1 if bm > am else -1)
            if lhs != rhs:
                bad.append((loads[-1], c, u, am, bm))
        out.append(_lr("L8 ACWR coupling sign law: sign(coupled-uncoupled)==sign(chronic_excl-acute)",
                       not bad, f"violations={bad}"))
    except Exception as exc:                                    # noqa: BLE001
        out.append(_lr("L8 ACWR coupling sign law", False, f"raised {exc!r}"))

    # ---- L9 : 单次课尖峰的边界 —— prior_max<=0 ⇒ 未定义（抛），相等 ⇒ 1.0 ----
    try:
        raised = False
        try:
            im.single_session_spike(60.0, 0.0)
        except ValueError:
            raised = True
        eq = im.single_session_spike(60.0, 60.0)
        out.append(_lr("L9 single-session spike: undefined at prior_max<=0, ==1.0 when equal",
                       raised and eq == 1.0,
                       f"raised_on_zero={raised} ; spike(60,60)={eq}"))
    except Exception as exc:                                    # noqa: BLE001
        out.append(_lr("L9 single-session spike boundary", False, f"raised {exc!r}"))

    # ---- L10 : 恒定量历史上两条 ACWR **同时** = 1.0（归一化闭合）----
    try:
        c, u = im.acwr_pair(_STEADY, p.acute_days, p.chronic_days)
        out.append(_lr("L10 ACWR == 1.0 on constant history (both calibers)",
                       c is not None and u is not None
                       and abs(c - 1.0) < 1e-12 and abs(u - 1.0) < 1e-12,
                       f"coupled={c} uncoupled={u} on a flat 28-day history"))
    except Exception as exc:                                    # noqa: BLE001
        out.append(_lr("L10 ACWR == 1.0 on constant history (both calibers)", False, f"raised {exc!r}"))

    return out


# ======================================================================
# 5. ⭐ 喂给算子律的**具名坏实现**（每条坏在一个位置，且**只**坏一条律）
# ======================================================================
# 判据（[[work-style-fed-target-must-isolate-the-assertion]]）：一条被别条蕴含的断言是**恒真**的。
# ⇒ 每喂一次，必须能答出「这次红的是**哪一条**」；故本表每条坏实现只坏一条律，
#   而 `--laws-selftest` 会**双向**核：该红的红 + 其余**保持绿**（隔离物证）。
def _bad_no_duration(dur_min, dhr, sex="M", coef_m=(0.64, 1.92), coef_f=(0.86, 1.67)):
    return 60.0 * dhr * banister_weight(dhr, sex, coef_m, coef_f)      # 时长被写死


def _bad_no_intensity(dur_min, dhr, sex="M", coef_m=(0.64, 1.92), coef_f=(0.86, 1.67)):
    return dur_min * banister_weight(0.70, sex, coef_m, coef_f)        # 强度被写死


def _bad_sex_ignored(dhr, sex="M", coef_m=(0.64, 1.92), coef_f=(0.86, 1.67)):
    return banister_weight(dhr, "M", coef_m, coef_f)                   # 性别被忽略


def _bad_edwards_nonmonotone(zm, weights=EDWARDS_WEIGHTS):
    return edwards_trimp(zm, (5.0, 1.0, 2.0, 3.0, 4.0))                # 权重非单调


def _bad_srpe_additive(dur_min, rpe):
    return dur_min + rpe                                               # 加法而非乘法


def _bad_monotony_scaled(week):
    m = monotony(week)
    mean = sum(float(x) for x in week) / len(week)
    return (m + 1.0) * (1.0 + mean) if math.isfinite(m) else m          # 不再尺度不变


def _bad_strain_additive(week):
    return weekly_load(week) + monotony(week)                          # 不再是乘积


def _bad_acwr_swapped(loads, acute=7, chronic=28):
    c, u = acwr_pair(loads, acute, chronic)
    return (u, c)                                                      # 两条口径被换位


def _bad_spike_returns_one(session_load, prior_max_load):
    return 1.0                                                         # 边界被抹掉


BAD_IMPLS: Dict[str, Impl] = {
    "no_duration": Impl(banister_trimp=_bad_no_duration),
    "no_intensity": Impl(banister_trimp=_bad_no_intensity),
    "sex_ignored": Impl(banister_weight=_bad_sex_ignored),
    "edwards_nonmonotone": Impl(edwards_trimp=_bad_edwards_nonmonotone),
    "srpe_additive": Impl(srpe_load=_bad_srpe_additive),
    "monotony_scaled": Impl(monotony=_bad_monotony_scaled),
    "strain_additive": Impl(strain=_bad_strain_additive),
    "acwr_swapped": Impl(acwr_pair=_bad_acwr_swapped),
    "spike_returns_one": Impl(single_session_spike=_bad_spike_returns_one),
}

# ⭐ 每条坏实现**应当**打红哪条律（空 = 应当**保持绿**，即隔离物证）
LAW_REDDEN_EXPECTED: Dict[str, Tuple[str, ...]] = {
    "no_duration": ("L1",),
    "no_intensity": ("L2",),
    "sex_ignored": ("L3",),
    "edwards_nonmonotone": ("L4",),
    "srpe_additive": ("L5",),
    "monotony_scaled": ("L6",),
    "strain_additive": ("L7",),
    "acwr_swapped": ("L8",),
    "spike_returns_one": ("L9",),
}


def law_id(law: str) -> str:
    return law.split(" ", 1)[0]
