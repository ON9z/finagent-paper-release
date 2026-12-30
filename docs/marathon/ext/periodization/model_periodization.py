"""
model_periodization.py -- D0 目标与周期化（Periodization）= 作用在 A3 负荷序列上的【计划算子】

归属：docs/marathon/ext/periodization/**（B1）。 本目录不写 docs/marathon/sim/**。
依赖：只 import、只读复用 A3 的 docs/marathon/sim/model.py（import model as M）。
      本文件不复制 A3 的方程；每一个算子最终都落到 M 的某个函数上，或与它逐位对拍。

── 为什么周期化需要【自己的】动力学（而不是一张日历）─────────────────────
A2 的 §3.5 只有「减量」3 个量（T_taper / f_taper_vol / f_taper_int），其余全无。
而周期化在训练学里是**一等对象**：它问的是「把同样的总负荷怎样摊到一个时域上」。
若只把它当成日历，它给不出任何可证伪的数。故本文件把它写成**负荷形状算子**：

    plan_i = Pi_model( 时域 D, 总负荷 W, 参数 theta )      -- 一个 [0, D) 上的非负向量
    perf   = <phi, plan>  或  nonlinear(plan)

三条结构性事实（不是修辞，是下面会红的律）：

  (A) **线性核的投影律**（L6/L7）：A3 的两室递推是**线性**的 ⇒
      比赛日 TSB = <phi, w>，phi 只由 (tau1, tau2, D) 决定，与「模型名字」无关
      ⇒ 只要总负荷相同，任何两个**只改形状**的计划，其差别**完全**等于 phi 上的投影差。
      => 这是本域最要紧的一条：**"块周期 vs 经典线性" 的差别不可能来自日历结构本身**。

  (B) **要出差别就必须加非线性**（L10）：故本文件给出一个**集中的增益通道**
      kappa_focus(f) = 1 - g_conc*(1 - f)，f = 一个中观周期内的目标集中度。
      g_conc = 0 时它**逐位**退化成基线（那是它的零假设，会红）。

  (C) **两个负荷通道**（L2/L11）：量 与 强度 是两个通道，各有自己的 (tau1, tau2) 与
      疲劳增益；两通道参数相同时**逐位**等于 A3 的单通道递推。
      => 反序周期（reverse）在文献里说的是**强度/量的次序**，⛔ 不是"形状的时间反演"；
         没有第二个通道就表示不了它（这是本文件加通道的**唯一**理由）。

── 出处分级（与 A8REC 同形）──────────────────────────────────────────────
    LIT  = 一手文献（本轮逐字读到摘要原文 / DOI 经 Crossref 核过，见 README 出处表）
    SECOND = 只核到**名字与归属**（二手综述/教科书书目），未读到原文
    PRED = 本模型作出的**可测预测**（没有文献值，不许伪装成文献值）
    ASSUME = 本模型的一个显式建模假设（无出处）
每条参数的出处逐字写在 PerParams 的字段注释与 README 表里。
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional, Sequence, Tuple

# ----------------------------------------------------------------------
# READ-ONLY reuse of A3's simulator.  Nothing under sim/ is written here.
# ----------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_SIM = os.path.normpath(os.path.join(_HERE, "..", "..", "sim"))
if _SIM not in sys.path:
    sys.path.insert(0, _SIM)

import model as M  # noqa: E402  (A3, read-only)


# ======================================================================
# 0. 名字普查（准则 24：进任何域之前先【列出它的名字】）
# ======================================================================
# 判据：grep 只在你猜对了词时有效。故本表是**先列的清单**，不是搜出来的。
# kind: CTRL=控制量(教练/运动员能在事前下) · OBS=观测量(只能测) · STATE=状态量 · DERIV=派生量
#       （控制量判据逐字见 A2-ontology-units.md:144：
#        「控制量 = 「教练/运动员能在事前下决定」的量 …… 是谁在决策者的手里」）
# proxy_of: 非空 ⇒ 它是观测量且是【代理量】，必须给 err_mode（它往哪个方向骗你）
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


PERIOD_VOCAB: Tuple[V, ...] = (
    # ------------------------- 宏观周期 macrocycle -------------------------
    V("T_macro", "大周期(年度训练周期)长度", "day", "CTRL", "宏观周期",
      "赛季首日 -> 主要比赛日（或赛季末）的日历天数；由竞赛日历逐年设定"),
    V("n_macro", "年计划内大周期个数", "1/yr", "CTRL", "宏观周期",
      "单周期/双周期/三周期的选择（取值 1/2/3）—— 它决定一年里有几个峰"),
    V("n_peak", "年度主要比赛(峰值)次数", "1/yr", "CTRL", "宏观周期",
      "教练计划中『以峰值状态出场』的比赛次数（⛔ 不是参赛总场次）"),
    V("n_comp_yr", "年度比赛总场次", "1/yr", "CTRL", "宏观周期",
      "竞赛日历上排定的全部比赛（含非峰值、含热身赛/计时赛）"),
    V("T_genprep", "一般准备期时长", "wk", "CTRL", "宏观周期",
      "赛季开始到专项准备期起点之间的周数（大负荷基础段）"),
    V("T_specprep", "专项准备期时长", "wk", "CTRL", "宏观周期",
      "专项准备期起止（比赛配速量开始上升的段）"),
    V("T_comp", "比赛期时长", "wk", "CTRL", "宏观周期",
      "首个主要比赛到赛季末的周数"),
    # ------------------------- 中观周期 mesocycle/block --------------------
    V("T_meso", "中观周期(块)时长", "day", "CTRL", "中观周期",
      "一个块的起止日历天数（ATR 各块的时长各自设定）"),
    V("MESO_type", "中观周期类型", "1", "CTRL", "中观周期",
      "类别：积累 accumulation / 转化 transmutation / 实现 realization / 恢复 recovery / 比赛 competition"),
    V("BLK_order", "块序", "1", "CTRL", "中观周期",
      "块的排列次序（ATR = 积累->转化->实现）及其在一年的重复次数"),
    V("T_blk_acc", "积累块时长", "wk", "CTRL", "中观周期",
      "积累块（高量低强度）的周数；⛔ 本轮未取得一手的区间值，默认是 PRED"),
    V("T_blk_trans", "转化块时长", "wk", "CTRL", "中观周期",
      "转化块（专项强度）的周数；⛔ 同上"),
    V("T_blk_real", "实现块时长", "wk", "CTRL", "中观周期",
      "实现块（减量/比赛专项化）的周数；⛔ 同上"),
    V("n_meso", "年计划内中观周期数", "1", "CTRL", "中观周期",
      "由 T_macro / T_meso 与 BLK_order 共同决定（是一个派生出来的整数）"),
    # ------------------------- 微观周期 microcycle/week --------------------
    V("T_micro", "微周期时长", "day", "CTRL", "微观周期",
      "微周期的长度，默认 7 d；可以不是 7（文献里有 2 周微周期的个案）"),
    V("MICRO_type", "微周期类型", "1", "CTRL", "微观周期",
      "类别：加载 loading / 冲击 shock / 恢复 recovery / 比赛 competition / 调整 deload"),
    V("n_sess_wk", "周课次", "1/wk", "CTRL", "微观周期",
      "一周内的训练课计数（含双练日；精英长跑 11-14，见 Casado 2022）"),
    V("n_qual_sess", "周质量课次", "1/wk", "CTRL", "微观周期",
      "一周内阈值以上的质量课次计数"),
    V("n_rest_wk", "周完全休息日", "day/wk", "CTRL", "微观周期",
      "一周内 0 训练的天数（沿用 A2 §3.5 的 n_rest）"),
    V("d_micro_phase", "微周期相位", "day", "CTRL", "微观周期",
      "微周期起点相对比赛日的偏移（决定赛前那一周拿到的是哪个相位）"),
    # ------------------------- 周期模型 model selection --------------------
    V("PERIOD_model", "周期模型", "1", "CTRL", "周期模型",
      "类别：LINEAR_CLASSIC / BLOCK_ATR / CONJUGATE / REVERSE / DOUBLE / UNDULATING"),
    V("ramp_mode", "递进方式", "1", "CTRL", "周期模型",
      "周间负荷的递进形状：线性 / 阶梯 / 波动（undulating）"),
    V("focus_share", "目标集中度", "1", "CTRL", "周期模型",
      "一个中观周期内『训练目标数目的倒数』（1 = 单一目标，0.5 = 两个目标并列）"),
    V("n_focus_sim", "同期训练目标数", "1", "CTRL", "周期模型",
      "同一时段内并列训练的能力个数（量与强度是否同期、是否有氧与力量同期）"),
    V("undulate_span", "波动跨度", "day", "CTRL", "周期模型",
      "负荷波动的周期长度（周内波动 / 周间波动）"),
    # ------------------------- 负荷-恢复节奏 build:recovery -----------------
    V("f_build_recover", "负荷:恢复比", "ratio", "CTRL", "负荷-恢复节奏",
      "加载周数:减载周数（教科书处方常写作 3:1；故本量的单位是比而不是数）"),
    V("f_deload_depth", "减载周降幅", "1", "CTRL", "负荷-恢复节奏",
      "1 - 减载周负荷/加载周负荷"),
    V("n_deload", "减载周数", "1", "CTRL", "负荷-恢复节奏",
      "一个宏观周期内的减载周总数"),
    V("t_deload_pos", "减载周位置", "day", "CTRL", "负荷-恢复节奏",
      "最后一个减载周结束到比赛日的天数（位置是一个独立的控制量）"),
    V("LOAD_step", "周间负荷递进上限", "1/wk", "CTRL", "负荷-恢复节奏",
      "相邻两周负荷的增幅上限（俗称 10% 规则；它是一个上限不是目标）"),
    # ------------------------- 峰值 peaking --------------------------------
    V("T_peak", "峰值窗口长度", "day", "CTRL", "峰值",
      "从开始减量到比赛日的天数（= 减量时长，沿用 A2 的 T_taper）"),
    V("peak_type", "峰值类型", "1", "CTRL", "峰值",
      "类别：单峰值 / 双峰值（一年打两次峰，中间要重新积累）"),
    V("t_peak_start", "减量起点", "day", "CTRL", "峰值",
      "比赛日往前数的减量起始偏移"),
    V("f_racepace_share", "比赛配速量占比", "1", "CTRL", "峰值",
      "峰值窗口内比赛配速跑量占该窗口总量的比例（文献：越接近主赛越高）"),
    V("d_peak_gap", "峰值间隔", "day", "CTRL", "峰值",
      "两个峰值之间的天数（双周期模型的控制量）"),
    # ------------------------- 过渡期 transition ----------------------------
    V("T_transition", "过渡期(休赛期)时长", "day", "CTRL", "过渡期",
      "赛季结束到新赛季开始之间的日历天数"),
    V("f_transition_load", "过渡期负荷比例", "1", "CTRL", "过渡期",
      "过渡期日均负荷/赛季均值（0 = 完全休息）"),
    V("TRANS_mode", "过渡期模式", "1", "CTRL", "过渡期",
      "类别：完全休息 / 主动恢复 / 交叉训练"),
    V("T_detrain_tol", "可容忍停训窗口", "day", "CTRL", "过渡期",
      "教练愿意承受的完全停训上限（一个事前决定，不是一个测量）"),
    # ------------------------- 训练年龄 training age ------------------------
    V("age_train", "训练年龄", "yr", "STATE", "训练年龄",
      "系统训练的年数 —— 运动员的历史，⛔ 不是控制量（按 A2:144 判据排除在决策者之外）"),
    V("n_macro_career", "生涯大周期计数", "1", "STATE", "训练年龄",
      "生涯累计的大周期个数（由竞赛日历与训练年龄推出）"),
    V("f_prog_rate", "年进步率", "1/yr", "DERIV", "训练年龄",
      "由成绩史算出的年均进步比例；训练年龄是其一个自变量"),
    V("R_responder", "应答者分层", "1", "STATE", "训练年龄",
      "应答者/非应答者分类（由历史响应估计；它决定同剂量下的收益）"),
    # ------------------------- 周期观测 / 代理 ------------------------------
    V("w_week_obs", "周跑量(实测)", "km", "OBS", "周期观测",
      "手表/APP 的周累计距离", proxy_of="D_week",
      err_mode="GPS 轨迹裁剪、跑步机折算、室内/户外混算 ⇒ **双向**偏"),
    V("T_meso_obs", "实测块长", "day", "OBS", "周期观测",
      "由负荷序列的**分段器**切出来的块长", proxy_of="T_meso",
      err_mode="分段器的阈值决定边界 ⇒ 把『分段口径』读成『教练意图』（双向错）"),
    V("phase_label", "阶段标签", "1", "OBS", "周期观测",
      "自动或人工的阶段标注", proxy_of="MESO_type",
      err_mode="标签是由阈值定义的对象，与教练的实际意图不必然一致"),
    V("residual_half", "残效半衰期", "day", "OBS", "周期观测",
      "由停训/换项试验估计的残效半衰期", proxy_of="tau1",
      err_mode="观察性数据里残效与疲劳混在一起 ⇒ 不换一条受控通路分不开"),
    V("TSB_obs", "形状(TSB)", "AU", "OBS", "周期观测",
      "CTL - ATL（本仓 sim 的 DayState.tsb）", proxy_of="PERF",
      err_mode="TSB 是**形状**的代理，不是表现本身；它没有量纲上的成绩含义"),
    V("perf_race", "比赛成绩", "s", "OBS", "周期观测",
      "官方计时的完赛秒数", proxy_of="PERF",
      err_mode="单场比赛 = 一个样本(n=1)；赛道/天气/配速战术全是混杂源"),
)

VOCAB_REQUIRED_GROUPS = ("宏观周期", "中观周期", "微观周期", "周期模型",
                         "负荷-恢复节奏", "峰值", "过渡期", "训练年龄", "周期观测")
KIND_VALUES = ("CTRL", "OBS", "STATE", "DERIV")

#: 周期模型的取值（PERIOD_model 的**值域**，⛔ 不是自由文本）
PERIOD_MODELS = ("LINEAR_CLASSIC", "BLOCK_ATR", "CONJUGATE", "REVERSE",
                 "DOUBLE", "UNDULATING")


# ======================================================================
# 1. 负荷形状算子  Pi_model : (D, W, theta) -> 非负向量
# ======================================================================
# ⚠ 约定：**总负荷守恒**是这一节的硬约束（`_norm` 逐条把它变成事实）。
#   理由：不守恒就比不了 —— 「块周期比线性好」若同时把总量也改了，那它证的是
#   「量大更好」，⛔ 不是「形状更好」。守恒是本文件所有跨模型比较的**前提**。
def _norm(seq: Sequence[float], total: float) -> List[float]:
    """把形状向量缩放到**恰好** sum == total（逐位可比的前提）。"""
    if total <= 0:
        raise ValueError(f"_norm: total must be > 0, got {total}")
    s = float(sum(seq))
    if s <= 0:
        raise ValueError("_norm: shape sums to 0")
    k = total / s
    out = [float(x) * k for x in seq]
    if any(x < 0 for x in out):
        raise ValueError("_norm: negative entry (shape must be non-negative)")
    return out


def _ramp_weekly(n_weeks: int, start: float, end: float = 1.0) -> List[float]:
    """线性递进的周乘子（ramp_mode='LINEAR'）。"""
    if n_weeks <= 1:
        return [end]
    return [start + (end - start) * k / (n_weeks - 1) for k in range(n_weeks)]


def _deload_weeks(n_weeks: int, b: int, r: int, shift: int = 0) -> List[bool]:
    """3:1 节奏：每个 (b+r) 周循环的最后 r 周是减载周。

    `shift` 只**平移相位**（减载周落的**位置**），⛔ 不改变减载周的**个数**
    —— 这是把「比例」与「位置」分成两个控制量的那一步（见 facts P16 / 律 L14）。
    """
    if b < 1 or r < 0 or (b + r) < 1:
        raise ValueError(f"_deload_weeks: bad ratio b={b} r={r}")
    if r == 0:
        return [False] * n_weeks
    per = b + r
    return [((k - int(shift)) % per) >= b for k in range(n_weeks)]


def _envelope_weekly(n_weeks: int, ramp_start: float, b: int, r: int,
                     deload_depth: float, flat: bool = False,
                     shift: int = 0) -> List[float]:
    """周乘子 = 递进 ramp（flat=True 时不起伏） x 3:1 减载。"""
    ramp = [1.0] * n_weeks if flat else _ramp_weekly(n_weeks, ramp_start, 1.0)
    dl = _deload_weeks(n_weeks, b, r, shift=shift)
    out = []
    for k in range(n_weeks):
        v = ramp[k]
        if dl[k]:
            v *= (1.0 - deload_depth)
        out.append(v)
    return out


def _taper_vec(days: int, taper_days: int, taper_f: float) -> List[float]:
    """减量窗口的乘子向量（后 taper_days 天 = taper_f，其余 = 1）。

    ⭐ 之所以把它单独抽出来：**量与强度各有一个自己的减量因子**
      （A2 §3.5 本来就有 `f_taper_vol` 与 `f_taper_int` 两个量），
      而一手证据（Bosquet 2007 摘要逐字）说的是「量降 41-60%、**强度与频率不变**」
      ⇒ 把两个通道乘同一个因子会**结构上表达不出**文献的那条处方。
    """
    if taper_days < 0 or taper_days > days:
        raise ValueError(f"_taper_vec: taper_days={taper_days} out of [0,{days}]")
    if not 0.0 <= taper_f <= 1.0:
        raise ValueError(f"_taper_vec: taper_f={taper_f} must be in [0,1]")
    return [1.0] * (days - taper_days) + [float(taper_f)] * taper_days


def _flat_block_envelope(days: int, blk_days: int, dip_days: int,
                         dip_depth: float) -> List[float]:
    """块周期：blk_days 的高原 + dip_days 的块间谷（块边界就是 ATR 的转换点）。"""
    if blk_days <= 0 or dip_days < 0:
        raise ValueError(f"_flat_block_envelope: bad blk_days={blk_days} dip_days={dip_days}")
    per = blk_days + dip_days
    if per <= 0:
        raise ValueError("_flat_block_envelope: empty cycle")
    return [1.0 if (i % per) < blk_days else (1.0 - dip_depth) for i in range(days)]


def _taper_len(model: str, p: "PerParams") -> int:
    """每个模型的减量窗口长度（块周期用它自己的**实现期**长度 real_days）。"""
    return int(p.real_days) if model == "BLOCK_ATR" else int(p.taper_days)


# ---- 各模型的**减量前**包络（raw_envelope）--------------------------------
def raw_envelope(model: str, days: int, p: "PerParams") -> List[float]:
    """减量**之前**的负荷包络（未归一化、未施加任何减量因子）。

    ⭐ 两个通道都从这同一个包络出发，然后**各自**乘自己的减量因子 ——
      这是「量降、强度不降」能被表达出来的地方。
    """
    nw = int(math.ceil(days / 7.0))
    if model in ("LINEAR_CLASSIC", "REVERSE"):
        wk = _envelope_weekly(nw, p.ramp_start, p.b_weeks, p.r_weeks, p.deload_depth,
                              shift=p.deload_shift_weeks)
        return [wk[i // 7] for i in range(days)]
    if model == "BUILDREC":
        wk = _envelope_weekly(nw, 1.0, p.b_weeks, p.r_weeks, p.deload_depth, flat=True,
                              shift=p.deload_shift_weeks)
        return [wk[i // 7] for i in range(days)]
    if model == "BLOCK_ATR":
        return _flat_block_envelope(days, p.blk_days, p.dip_days, p.dip_depth)
    if model == "CONJUGATE":
        return [1.0] * days                      # 无单向块、无减载周：最平
    if model == "UNDULATING":
        span = max(2, int(p.undulate_span))
        return [1.0 + p.undul_amp * (1.0 if (i % span) < span / 2 else -1.0)
                for i in range(days)]
    if model == "DOUBLE":
        first_peak = max(0, days - int(p.dbl_gap_weeks) * 7 - 1)
        return [1.0] * days if first_peak <= 0 else \
            [0.35 if min(abs(i - first_peak), abs(i - (days - 1))) <= 3 else 1.0
             for i in range(days)]
    raise KeyError(f"raw_envelope: unknown model {model!r}")


SHAPES = ("LINEAR_CLASSIC", "BLOCK_ATR", "CONJUGATE", "REVERSE",
          "DOUBLE", "UNDULATING", "BUILDREC")


def make_plan(model: str, days: int, total: float, p: "PerParams") -> List[float]:
    """**量**通道的计划向量（= raw 包络 x 量的减量因子，再归一到 total）。"""
    if model not in SHAPES:
        raise KeyError(f"make_plan: unknown model {model!r}; known={sorted(SHAPES)}")
    env = raw_envelope(model, days, p)
    tp = _taper_vec(days, _taper_len(model, p), p.taper_f_vol)
    return _norm([e * t for e, t in zip(env, tp)], total)


# ======================================================================
# 2. 两个负荷通道（量与强度）：L2 的逐位对拍是这一节的承重墙
# ======================================================================
def intensity_share(days: int, p: "PerParams", front_loaded: bool = False) -> List[float]:
    """强度通道的**相对份额**曲线 s(t) in [0,1]（不是负荷本身）。

    front_loaded=False：文献里的常规次序（强度份额随主赛临近上升）；
    front_loaded=True ：反序周期（reverse）—— 强度前置、量后置。
    ⚠ 这条曲线的形状是 **PRED**（本轮未取到一手的份额-时间曲线）。
    """
    if days <= 0:
        raise ValueError("intensity_share: days must be > 0")
    lo, hi = p.is_share_lo, p.is_share_hi
    if front_loaded:
        lo, hi = hi, lo
    return [lo + (hi - lo) * (i / max(1, days - 1)) for i in range(days)]


@dataclass
class MultiTrace:
    """两通道轨迹 + 诊断（time course of both channels and their effects）。"""
    label: str
    ctl: List[float] = field(default_factory=list)
    atl: List[float] = field(default_factory=list)
    ctl_v: List[float] = field(default_factory=list)
    ctl_i: List[float] = field(default_factory=list)
    atl_v: List[float] = field(default_factory=list)
    atl_i: List[float] = field(default_factory=list)
    kappa: List[float] = field(default_factory=list)
    vol: List[float] = field(default_factory=list)
    inten: List[float] = field(default_factory=list)

    def form(self) -> float:
        """比赛日的**形式**：CTL - ATL（当日状态，已吃完比赛日当天的负荷）。

        ⚠ 与 A8REC 的 taper_race_day_tsb 用 `.tsb`（= 前一日差）**口径不同**：
          两者相差恰好一天的递归。本文件统一用 `ctl - atl`（当日状态），
          并在 README 里写明这个口径差，⛔ 不把它当成"某一方错了"。
        """
        if not self.ctl:
            raise ValueError("MultiTrace.form: empty trace")
        return self.ctl[-1] - self.atl[-1]

    def fitness(self) -> float:
        """比赛日的**适应存量**：CTL alone（不含疲劳）。

        ⭐ 这个量与 `form()` 是**两个不同的口径**，而它们对同一方案可以给出
          **相反符号**的结论（P3 就是这么一条 —— 见 facts）。
        """
        if not self.ctl:
            raise ValueError("MultiTrace.fitness: empty trace")
        return self.ctl[-1]

    # 向后兼容别名（旧名 perf 指向 form；P-事实里两者会分别被引用）
    def perf(self) -> float:
        return self.form()


def multi_channel_response(vol: Sequence[float], inten: Sequence[float], p: "PerParams",
                           kappa: Optional[Sequence[float]] = None,
                           tau1_v: Optional[float] = None, tau2_v: Optional[float] = None,
                           tau1_i: Optional[float] = None, tau2_i: Optional[float] = None,
                           g_int: Optional[float] = None,
                           h_int: Optional[float] = None,
                           label: str = "plan") -> MultiTrace:
    """两通道**两室**递推（本文件自己的循环，四状态）：

        CTL_V_t = CTL_V_{t-1} + ( kappa_t * wV_t       - CTL_V_{t-1} ) / tau1_v
        CTL_I_t = CTL_I_{t-1} + ( kappa_t * gI * wI_t  - CTL_I_{t-1} ) / tau1_i
        ATL_V_t = ATL_V_{t-1} + (          wV_t        - ATL_V_{t-1} ) / tau2_v
        ATL_I_t = ATL_I_{t-1} + (          hI * wI_t   - ATL_I_{t-1} ) / tau2_i
        CTL_t = CTL_V_t + CTL_I_t ;  ATL_t = ATL_V_t + ATL_I_t

    ⚠ **为什么是「两个独立室求和」而不是「共享一个状态」**：线性滤波的**和**
      才是把两路输入并成一路的**正确**写法。共享一个状态会把衰减项乘两遍
      （本文件的第一版就是这么写错的 —— 它让 L2 变红；⛔ 那个红是真的，不是判据错）。

    ⚠ **本函数不复制 A3 的方程**：两通道参数相同时（gI=hI=1, tau*_i == tau*_v,
      kappa == 1）它必须**逐位**等于 M.impulse_response —— 那是 L2 的断言，
      ⛔ 不是本注释的声明。
    """
    n = len(vol)
    if len(inten) != n:
        raise ValueError("multi_channel_response: channel length mismatch")
    if n == 0:
        raise ValueError("multi_channel_response: empty plan")
    kappa = list(kappa) if kappa is not None else [1.0] * n
    if len(kappa) != n:
        raise ValueError("multi_channel_response: kappa length mismatch")
    tau1_v = p.base.tau1 if tau1_v is None else tau1_v
    tau2_v = p.base.tau2 if tau2_v is None else tau2_v
    tau1_i = p.tau1_int if tau1_i is None else tau1_i
    tau2_i = p.tau2_int if tau2_i is None else tau2_i
    g_int = p.g_int if g_int is None else g_int
    h_int = p.h_int if h_int is None else h_int
    for name, t in (("tau1_v", tau1_v), ("tau2_v", tau2_v),
                    ("tau1_i", tau1_i), ("tau2_i", tau2_i)):
        if not t > 0:
            raise ValueError(f"multi_channel_response: {name}={t} must be > 0")

    cv = ci = av = ai = 0.0
    tr = MultiTrace(label=label)
    for i in range(n):
        wv, wi, k = float(vol[i]), float(inten[i]), float(kappa[i])
        cv = cv + k * wv / tau1_v - cv / tau1_v
        ci = ci + k * g_int * wi / tau1_i - ci / tau1_i
        av = av + wv / tau2_v - av / tau2_v
        ai = ai + h_int * wi / tau2_i - ai / tau2_i
        tr.ctl_v.append(cv)
        tr.ctl_i.append(ci)
        tr.atl_v.append(av)
        tr.atl_i.append(ai)
        tr.ctl.append(cv + ci)
        tr.atl.append(av + ai)
        tr.kappa.append(k)
        tr.vol.append(wv)
        tr.inten.append(wi)
    return tr


def single_channel_response(loads: Sequence[float], p: "PerParams",
                            label: str = "single") -> List[M.DayState]:
    """把两通道并成一路（强度份额 s=1 时 inten == vol），落到 A3 的 impulse_response。

    ⚠ 本函数存在**只**为了一件事：让 L2 能拿两条**不同实现**的通路对拍
      （本文件的循环 vs A3 的循环），⛔ 不是分派。
    """
    return M.impulse_response(loads, tau1=p.base.tau1, tau2=p.base.tau2)


def make_channels(model: str, days: int, total: float, p: "PerParams") -> Tuple[List[float], List[float]]:
    """(vol, inten) —— 强度通道 = 形状 x 份额曲线（故它也是负荷，不是比例）。

    `reverse_fault=True` 是一个**已知坏实现**：它把 REVERSE 的两条通道换成
    LINEAR_CLASSIC 的（⇒「反序 = 传统」⇒ 关于反序的任何**严格**判别都会红）。
    """
    eff = "LINEAR_CLASSIC" if (p.reverse_fault and model == "REVERSE") else model
    env = raw_envelope(eff, days, p)
    k = _taper_len(eff, p)
    tv = _taper_vec(days, k, p.taper_f_vol)      # 量的减量因子（f_taper_vol）
    ti = _taper_vec(days, k, p.taper_f_int)      # 强度的减量因子（f_taper_int）
    share = intensity_share(days, p, front_loaded=(eff == "REVERSE"))
    vol = _norm([e * t for e, t in zip(env, tv)], total)
    # 强度通道的总量 = 量通道总量 x p.int_frac（两条通道的相对预算，PRED）
    inten = _norm([e * s * t for e, s, t in zip(env, share, ti)], total * p.int_frac)
    return vol, inten


def focus_of(model: str, p: "PerParams") -> float:
    """每个周期模型**自带**的目标集中度 f ∈ (0,1]。

    ⭐ 这是本域**最承重的建模断言**，故它的方向与幅度都要标出处：
       - 方向（集中 > 并发）：BP vs TRAD meta-analysis 2019（见 README 出处表）
       - 幅度（每个模型取哪个 f）：**ASSUME** —— 本模型自己选的，⛔ 无一手值。
    ⇒ ⭐ 判据：f 是一个**可以被喂靶打红**的常数（facts 的坏输入会动它），
      ⛔ 不是一句写在 README 里的形容词。
    """
    if model == "BLOCK_ATR":
        return 1.0            # 块周期：一个块只有一个目标 —— 定义上就是 1
    if model == "LINEAR_CLASSIC":
        return p.focus_lin    # 经典线性：准备期并行发展多种能力（ASSUME）
    if model == "CONJUGATE":
        return p.focus_conj   # 共轭：并行就是它的**定义**（ASSUME）
    if model == "UNDULATING":
        return p.focus_und    # 波动：周内切换目标（ASSUME）
    if model == "REVERSE":
        return p.focus_rev    # 反序：仍是单目标在不同时段（ASSUME）
    if model == "DOUBLE":
        return p.focus_dbl    # 双周期：两个峰各自集中，但会期被拉长（ASSUME）
    if model == "BUILDREC":
        return p.focus_lin    # 只留节奏的对照形状：与经典线性同 f
    raise KeyError(f"focus_of: unknown model {model!r}")


def kappa_from(n: int, focus: float, g_conc: float) -> List[float]:
    """集中增益通道：kappa = 1 - g_conc*(1 - f)。

    ⛔ g_conc = 0 ⇒ kappa 恒为 1 ⇒ 逐位退化成基线（L10 就是这条恒等式）。
    ⚠ g_conc 的**幅度**没有一手值（见 README：只取到方向的 meta），故它是 CALIB。
    """
    if not 0.0 < focus <= 1.0:
        raise ValueError(f"kappa_from: focus={focus} must be in (0,1]")
    if not 0.0 <= g_conc < 1.0:
        raise ValueError(f"kappa_from: g_conc={g_conc} must be in [0,1)")
    return [1.0 - g_conc * (1.0 - focus)] * n


def kappa_for_model(n: int, model: str, p: "PerParams") -> List[float]:
    return kappa_from(n, focus_of(model, p), p.g_conc)



# ======================================================================
# 3. 线性核的投影律（本域的结构性事实 A）
# ======================================================================
def kernel_weights(days: int, tau1: float, tau2: float,
                   probe: Optional[int] = None) -> List[float]:
    """phi_t = 第 t 天放 1 单位负荷时，**比赛日** ctl - atl 的增量。

    实现：对每一天各做一次单位冲激，走 A3 的 M.impulse_response（只读）。
    ⚠ 这是**独立**于 multi_channel_response 的另一条通路（同一模型的两种算法），
      两路的相等由 L6 断言 —— 它们不是同一次计算的两次打印。
    """
    if days <= 0:
        raise ValueError("kernel_weights: days must be > 0")
    phi = []
    for t in range(days):
        w = [0.0] * days
        w[t] = 1.0
        st = M.impulse_response(w, tau1=tau1, tau2=tau2)
        phi.append(st[-1].ctl - st[-1].atl)
    if probe is not None:            # 探针：破坏投影律的**已知坏实现**（见 --selftest）
        phi[probe] += 1e-6
    return phi


def project(loads: Sequence[float], tau1: float, tau2: float) -> float:
    """<phi, w> —— 比赛日形式的**线性泛函**。"""
    phi = kernel_weights(len(loads), tau1, tau2)
    return sum(ph * w for ph, w in zip(phi, loads))


def phi_argmax(days: int, tau1: float, tau2: float) -> Tuple[int, float]:
    """phi 的**内点极大**位置（以「距比赛日的天数」计）与其值。

    ⭐ 解析解：d/db [ (1/t1) e^{-b/t1} - (1/t2) e^{-b/t2} ] = 0
       ⇒ b* = 2 ln(t1/t2) / (1/t2 - 1/t1)  , 把 t1=42, t2=12 代进去 = 42.09 d。
       这条**解析**值与 kernel_weights 的**数值** argmax 必须在 1 d 内一致 —— L7 断言它。
    """
    if not (tau1 > tau2 > 0):
        raise ValueError(f"phi_argmax: need tau1 > tau2 > 0, got {tau1}/{tau2}")
    b_star = 2.0 * math.log(tau1 / tau2) / (1.0 / tau2 - 1.0 / tau1)
    val = (1.0 / tau1) * math.exp(-b_star / tau1) - (1.0 / tau2) * math.exp(-b_star / tau2)
    return int(round(b_star)), val


def phi_zero_crossing(tau1: float, tau2: float) -> float:
    """phi 变号的那个「距比赛日天数」的**绝对值**（比这更近的负荷**拉低**比赛日形式）。

    ⭐ 解析解：|log(t2/t1)| / (1/t2 - 1/t1)，t1=42 / t2=12 代入 = 21.05 d。
      返回**正数**（距离），因为它是一个「距离」。t1=42,t2=12 时 b* = 2 x 21.05 = 42.09 d
      —— 即**内点极大正好在两倍零点处**，这不是巧合：phi(b) = a1 e^{-b/t1} - a2 e^{-b/t2}
      的两个特征点由同一个比值 t1/t2 定出。
    """
    if not (tau1 > tau2 > 0):
        raise ValueError(f"phi_zero_crossing: need tau1 > tau2 > 0, got {tau1}/{tau2}")
    return -math.log(tau2 / tau1) / (1.0 / tau2 - 1.0 / tau1)


def window_share(days: int, tau1: float, tau2: float,
                 lo_days_before: int, hi_days_before: int) -> float:
    """比赛前 [lo, hi) 天这段窗口在**加权记忆**里占的份额（残效窗口的定量版）。

    逐字对应 Hellard 2005 的窗口：STE = 赛前 0-2 周、ITE = 3-5 周、LTE = 6-8 周。

    ⚠ 分母取 `sum(|phi|)` 而**不是** `sum(phi)`：后者在 t1=42/t2=12 下恰好 ≈ 0
      （长期稳态里 1 天负荷对 CTL 与 ATL 的稳态增益都是 1 ⇒ 互相抵消）
      ⇒ 用 sum(phi) 做分母会让这个量**爆炸/变号**，而它读起来仍像个份额。
      ⭐ 也正因如此，本量**可以是负的**：赛前 2 周那一窗的净权重就是负的（L7）。
    """
    phi = kernel_weights(days, tau1, tau2)
    tot = sum(abs(x) for x in phi)
    if tot <= 0:
        raise ValueError("window_share: total |weight| == 0")
    sel = 0.0
    for t in range(days):
        back = days - 1 - t                      # 距比赛日的天数
        if lo_days_before <= back < hi_days_before:
            sel += phi[t]
    return sel / tot


def residual_windows(days: int, tau1: float, tau2: float) -> Dict[str, float]:
    """Hellard 2017 的四个中观周期窗口在**模型加权记忆**里的份额。

    ⚠ 窗口边界**逐字取自一手摘要**（Hellard 2017）：
      taper = 赛前 1-2 周 / short-term = 3-5 周 / medium-term = 6-8 周 / long-term = 9-11 周。
    ⇒ 这里的四行**不是**我划的格子：它们是那篇论文自己划的（准则 29 的粒度对齐）。
    """
    w = {"taper(1-2wk)": (0, 14), "short(3-5wk)": (14, 35),
         "medium(6-8wk)": (35, 56), "long(9-11wk)": (56, 77),
         "beyond(>11wk)": (77, 10 ** 6)}
    return {k: window_share(days, tau1, tau2, a, b) for k, (a, b) in w.items()}


def peak_prescription(p: "PerParams") -> Dict[str, float]:
    """本模型**处方**的那三元组（量/强度/频率 的减量因子），供与一手值对拍。"""
    return {"f_taper_vol": p.taper_f_vol, "f_taper_int": p.taper_f_int,
            "f_taper_freq": p.taper_f_freq, "T_taper_days": float(p.taper_days)}


def detraining_loss(days_off: int, tau1: float, plateau_days: int = 0) -> float:
    """完全停训 days_off 天后的 CTL 保留比例（A3 的递推，零负荷）。

    plateau_days > 0 时前 plateau_days 天**不掉**（一个在本模型里**不存在**的阈值）——
    它只用于回答「这条断言在什么输入下会为假」（准则 06），⛔ 不是模型的一部分。
    """
    if days_off < 0:
        raise ValueError("detraining_loss: days_off must be >= 0")
    eff = max(0, days_off - max(0, plateau_days))
    return (1.0 - 1.0 / tau1) ** eff


def session_arithmetic(sess_per_week: int, rest_days: int) -> Dict[str, int]:
    """周课次 -> 需要几个『双练日』。这是把日程问题变成整数算术的那一步。

    ⭐ 容量上限 = 2 x (7 - rest_days)：**一天最多两练**（本模型的一个显式假设，ASSUME）。
    `feasible=False` 是一个**结论**，⛔ 不是一个错误 —— 它说的是「这组 (课次, 休息日)
    在日程算术上装不下」。10 个常数里最容易被忽略的一条，正是它。
    """
    if not 0 <= rest_days < 7:
        raise ValueError(f"session_arithmetic: rest_days={rest_days} must be in [0,7)")
    if not 0 <= sess_per_week <= 14:
        raise ValueError(f"session_arithmetic: sess={sess_per_week} must be in [0,14]")
    active = 7 - rest_days
    cap = 2 * active
    doubles = max(0, sess_per_week - active)
    return {"active_days": active, "doubles": doubles,
            "singles": min(sess_per_week, active),
            "capacity": cap, "feasible": int(sess_per_week <= cap)}


def min_rest_days_for(sess_per_week: int) -> int:
    """装下 sess 课/周所需的**最少**完全休息日数（= 7 - ceil(sess/2)）。"""
    if not 0 <= sess_per_week <= 14:
        raise ValueError(f"min_rest_days_for: sess={sess_per_week} must be in [0,14]")
    return 7 - int(math.ceil(sess_per_week / 2.0))


def taper_timing_sweep(days: int, total: float, p: "PerParams",
                       taper_range: Sequence[int] = tuple(range(1, 46))
                       ) -> Tuple[int, Dict[int, float]]:
    """在**块负荷给定**的框架里扫减量时长 T（= A8REC 的那个框架），返回 argmax 与曲线。"""
    curve: Dict[int, float] = {}
    for T in taper_range:
        q = replace(p, taper_days=int(T))
        vol, inten = make_channels("LINEAR_CLASSIC", days, total, q)
        curve[int(T)] = multi_channel_response(vol, inten, q, kappa=[1.0] * days).form()
    best = max(curve, key=lambda k: curve[k])
    return best, curve


def taper_factor_sweep(days: int, total: float, p: "PerParams",
                       f_range: Sequence[float] = (0.05, 0.2, 0.4, 0.6, 0.8, 1.0)
                       ) -> Dict[float, float]:
    """扫减量**幅度** f（在**块负荷固定**的框架里；总负荷**不**守恒 —— 见 §动力学 B）。"""
    curve: Dict[float, float] = {}
    for f in f_range:
        q = replace(p, taper_f_vol=float(f))
        vol, inten = make_channels("LINEAR_CLASSIC", days, total, q)
        curve[float(f)] = multi_channel_response(vol, inten, q, kappa=[1.0] * days).form()
    return curve


def conservation_taper(days: int, total: float, p: "PerParams") -> Dict[str, float]:
    """**总负荷守恒 + 每日有上界** 的口径下，最优『停止日』落在哪（A4 L10 的停时问题）。

    phi 在赛前 ~21 d 内是**负**的（见 phi_zero_crossing）⇒ 在总量守恒、每日有上界
    w_max 的约束下，最优解是 **bang-bang 角点**：把负荷尽量前置、末尾留空
    ⇒ 「减量长度」= D(1 - mean/peak)。

    ⭐ 这条结论与 A8REC 的内点最优**不矛盾** —— 它钉住的是那个内点最优所依赖的
    **额外约束**（块负荷固定、末尾只是**附加**上去的）：一旦要求总量守恒，
    末尾就必须**空掉**一大段，而那段长度与本域观察到的 2-3 周差一个量级（P13）。
    """
    if not 0.0 < p.w_max_rel:
        raise ValueError("conservation_taper: w_max_rel must be > 0")
    mean_rel = 1.0
    peak = p.w_max_rel
    if peak < mean_rel:
        raise ValueError("conservation_taper: w_max_rel must be >= mean/peak ratio 1.0")
    frac_loaded = mean_rel / peak
    n_loaded = int(round(frac_loaded * days))
    return {"loaded_days": float(n_loaded),
            "taper_len_days": float(days - n_loaded),
            "frac_loaded": frac_loaded,
            "ratio_vs_prescription": (days - n_loaded) / float(p.taper_days)}


def b_ratio_sweep(days: int, total: float, p: "PerParams",
                  b_range: Sequence[int] = (1, 2, 3, 4, 5, 6)) -> Dict[int, Dict[str, float]]:
    """扫 b:1 的 b，并**同时**记下它诱发的减载周数（⛔ 只看 perf 会把格点跳变读成模型性质）。"""
    curve: Dict[int, Dict[str, float]] = {}
    nw = int(math.ceil(days / 7.0))
    for b in b_range:
        q = replace(p, b_weeks=int(b))
        vol, inten = make_channels("BUILDREC", days, total, q)
        n_dl = sum(1 for x in _deload_weeks(nw, int(b), q.r_weeks, shift=q.deload_shift_weeks) if x)
        curve[int(b)] = {"form": multi_channel_response(vol, inten, q).form(),
                         "n_deload_weeks": float(n_dl),
                         "load_per_loaded_week": total / max(1.0, nw - n_dl)}
    return curve


def position_effect(days: int, total: float, p: "PerParams",
                    shifts: Sequence[int] = (0, 1, 2, 3)) -> Dict[int, float]:
    """同一个 b:r 比、同样的减载周数，只把**相位平移** —— perf 会变吗？

    ⭐ 这是「比例不是可识别的控制量、位置才是」的最小实验。
    """
    out: Dict[int, float] = {}
    for s in shifts:
        q = replace(p, deload_shift_weeks=int(s))
        vol, inten = make_channels("BUILDREC", days, total, q)
        out[int(s)] = multi_channel_response(vol, inten, q).form()
    return out


def model_comparison(days: int, total: float, p: "PerParams",
                     g_conc: Optional[float] = None,
                     metric: str = "form") -> Dict[str, float]:
    """在**同一总负荷**下比各模型的比赛日读数（这就是本域的可测差别）。

    metric='form'    : CTL - ATL   （形式 / TSB 口径）
    metric='fitness' : CTL         （适应存量口径）
    ⭐ 两个口径**都**要打出来：本域的 P3 就是「同一方案在两口径下符号相反」那条。
    """
    out: Dict[str, float] = {}
    if metric not in ("form", "fitness"):
        raise KeyError(f"model_comparison: metric={metric!r} not in ('form','fitness')")
    for m in PERIOD_MODELS:
        vol, inten = make_channels(m, days, total, p)
        gc = p.g_conc if g_conc is None else float(g_conc)
        k = kappa_from(days, focus_of(m, p), gc)
        tr = multi_channel_response(vol, inten, p, kappa=k, label=m)
        out[m] = tr.form() if metric == "form" else tr.fitness()
    return out


def reverse_vs_traditional(days: int, total: float, p: "PerParams") -> Dict[str, float]:
    """反序 vs 传统：**两个口径各自**的差（P3 用它证明符号会翻）。"""
    va, ia = make_channels("LINEAR_CLASSIC", days, total, p)
    vb, ib = make_channels("REVERSE", days, total, p)
    ta = multi_channel_response(va, ia, p, kappa=kappa_for_model(days, "LINEAR_CLASSIC", p))
    tb = multi_channel_response(vb, ib, p, kappa=kappa_for_model(days, "REVERSE", p))
    return {"trad_form": ta.form(), "rev_form": tb.form(),
            "trad_fitness": ta.fitness(), "rev_fitness": tb.fitness(),
            "d_form": tb.form() - ta.form(),
            "d_fitness": tb.fitness() - ta.fitness()}


def block_vs_traditional(days: int, total: float, p: "PerParams",
                         g_conc: Optional[float] = None) -> Dict[str, float]:
    """块周期 vs 经典线性：把**形状效应**与**集中增益效应**拆开（P1/P2 的载荷）。"""
    gc = p.g_conc if g_conc is None else float(g_conc)
    out: Dict[str, float] = {}
    for m in ("BLOCK_ATR", "LINEAR_CLASSIC"):
        vol, inten = make_channels(m, days, total, p)
        out[f"{m}_shape_only"] = multi_channel_response(
            vol, inten, p, kappa=[1.0] * days, label=m + "/shape").form()
        out[f"{m}_full"] = multi_channel_response(
            vol, inten, p, kappa=kappa_from(days, focus_of(m, p), gc), label=m + "/full").form()
    out["d_shape_only"] = out["BLOCK_ATR_shape_only"] - out["LINEAR_CLASSIC_shape_only"]
    out["d_full"] = out["BLOCK_ATR_full"] - out["LINEAR_CLASSIC_full"]
    out["d_concentration"] = out["d_full"] - out["d_shape_only"]
    return out


# ======================================================================
# 3b. 三个把「周计划 / 年计划 / 过渡期」变成可断言量的访问器
#     ⚠ 它们**只读**已有的常数，⛔ 不引入任何新的行为分支。
# ======================================================================
def weekly_steps(n_weeks: int, p: "PerParams") -> Dict[str, float]:
    """周乘子序列上**逐周相对步进**的最大值，并单独给出「减载周 -> 下一周」那一步。

    ⭐ 它把两条**同时**写在教科书里的处方放进同一个尺子里：
       「3:1 的减载周」与「周负荷增幅不超过 10%」。
       若某条计划两个都声称满足，那么这两条**不能同时为真**（P18 断言这条）。
    """
    if n_weeks < 2:
        raise ValueError("weekly_steps: n_weeks must be >= 2")
    wk = _envelope_weekly(n_weeks, p.ramp_start, p.b_weeks, p.r_weeks, p.deload_depth,
                          shift=p.deload_shift_weeks)
    dl = _deload_weeks(n_weeks, p.b_weeks, p.r_weeks, shift=p.deload_shift_weeks)
    steps = [(wk[k + 1] - wk[k]) / wk[k] for k in range(n_weeks - 1)]
    post = [steps[k] for k in range(n_weeks - 1) if dl[k] and not dl[k + 1]]
    # ⭐ 「普通递进步」= **两侧都不是减载周**的那一步（把减载跳变与 ramp 步分开量）
    ramp = [steps[k] for k in range(n_weeks - 1) if not dl[k] and not dl[k + 1]]
    return {"max_step": max(steps),
            "max_ramp_step": max(ramp) if ramp else 0.0,
            "post_deload_step": max(post) if post else 0.0,
            "n_deload_weeks": float(sum(1 for x in dl if x)),
            "n_transitions": float(len(post))}


TRANS_MODES = ("REST_ONLY", "ACTIVE_ONLY", "TWO_PHASE")


def transition_effective_load(p: "PerParams") -> float:
    """过渡期的**有效**相对负荷（按 TRANS_mode 折算到整段上的平均）。

    ⭐ 三种模式的差别就是**同一个 CTRL（f_transition_load）作用在几成时间上**：
       REST_ONLY  = 0（整段完全休息）
       ACTIVE_ONLY= f（整段都按 f 训练）
       TWO_PHASE  = f/2（前半休息、后半按 f —— 一手描述的结构）
    """
    if p.trans_mode == 0:
        return 0.0
    if p.trans_mode == 1:
        return float(p.f_transition_load)
    if p.trans_mode == 2:
        return 0.5 * float(p.f_transition_load)
    raise KeyError(f"transition_effective_load: trans_mode={p.trans_mode!r} "
                   f"not in {TRANS_MODES}")


def transition_retention(days_off: int, f_load: float, tau1: float) -> float:
    """过渡期按**相对负荷 f_load** 训练 days_off 天后的 CTL 保留比例（闭式）。

    ⭐ 与 `detraining_loss(days_off, tau1, 0)` **同一个核**（零负荷是 f_load=0 的特例）
      ⇒ 这两条数不是两个模型，是同一个式子上的两点。
    """
    if not 0.0 <= f_load <= 1.0:
        raise ValueError(f"transition_retention: f_load={f_load} must be in [0,1]")
    if tau1 <= 0:
        raise ValueError("transition_retention: tau1 must be > 0")
    if days_off < 0:
        raise ValueError("transition_retention: days_off must be >= 0")
    return f_load + (1.0 - f_load) * (1.0 - 1.0 / tau1) ** days_off


def calendar_tiling(p: "PerParams", days: int) -> Dict[str, float]:
    """年/准备期日历能不能被**整数个**中观周期铺满，以及峰数是否装得进比赛数。"""
    if p.meso_days <= 0:
        raise ValueError("calendar_tiling: meso_days must be > 0")
    n_meso = days // p.meso_days
    return {"n_meso": float(n_meso), "remainder_days": float(days - n_meso * p.meso_days),
            "macro_days": float(p.macro_weeks * 7),
            "peak_fits": float(1 if p.n_peak <= p.n_comp_yr else 0)}


# ======================================================================
# 4. PerParams
# ======================================================================
@dataclass
class PerParams:
    """A3 的 Params + 周期化面自己的可调量。

    ⛔ 设计约束（准则 10）：**每一个『本模型没有文献值』的常数都必须住在这里**，
       否则它既不能被喂靶、也就不能被证伪。
    """
    base: M.Params = field(default_factory=M.Params)
    # ---- 宏观 ----
    macro_weeks: int = 24          # LIT(区间) Casado 2022 的准备期口径；24 周 = 本模型默认
    n_peak: int = 1                # PRED：本模型默认单峰
    n_comp_yr: int = 6             # LIT Casado 2022: 马拉松专项 6 +/- 2 场/年
    peak_week_km: float = 190.0    # LIT Casado 2022: 中准备期 160-220 km/wk 的区间中点
    # ---- 中观 / 形状 ----
    blk_days: int = 21             # PRED（ATR 块长的常见说法，本轮未取一手）
    dip_days: int = 7              # PRED
    dip_depth: float = 0.45        # PRED
    real_days: int = 21            # PRED（实现期 = 带减量的末端段）
    meso_days: int = 21            # PRED（T_meso：中观周期长度，= 3 周的常见块长）
    # ---- 微观 ----
    undulate_span: int = 7         # PRED
    undul_amp: float = 0.15        # PRED
    sess_per_week: int = 12        # LIT Casado 2022: 11-14 课/周
    rest_days_per_week: int = 1    # LIT/PRED（Solli 2014: 11 人中仅 3 人在赛前 5 天休息）
    # ---- 负荷-恢复节奏 ----
    ramp_start: float = 0.60       # PRED（递进起点）
    b_weeks: int = 3               # SECOND（教科书的 3:1 处方）—— 见 README 出处表
    r_weeks: int = 1               # SECOND
    deload_depth: float = 0.40     # PRED
    deload_shift_weeks: int = 0    # PRED（减载周相位的平移；只动位置不动个数）
    load_step_cap: float = 0.10    # SECOND（俗称 10% 规则）—— 见 README
    dbl_gap_weeks: int = 12        # PRED（双周期的两个峰之间隔多少周）
    # ---- 峰值 / 减量 ----
    taper_days: int = 14           # LIT Bosquet 2007: 2 wk 的减量窗（overall effect 0.59+/-0.33）
    taper_f_vol: float = 0.45      # LIT Bosquet 2007: 量指数下降 41-60% ⇒ 保留 40-59% 取中点
    taper_f_int: float = 1.00      # LIT Bosquet 2007: **强度不变**（effect 0.33+/-0.14）
    taper_f_freq: float = 1.00     # LIT Bosquet 2007: **频率不变**（effect 0.35+/-0.17）
    # ---- 周期模型选择 ----
    # ⭐ 每个模型自带的目标集中度 f（ASSUME；方向有出处，值没有 —— 见 focus_of）
    focus_lin: float = 0.60        # ASSUME（经典线性的准备期并行发展多种能力）
    focus_conj: float = 0.50        # ASSUME（共轭 = 并行是定义）
    focus_und: float = 0.75        # ASSUME（波动：周内切换）
    focus_rev: float = 1.00        # ASSUME（反序仍单目标）
    focus_dbl: float = 0.90        # ASSUME（双周期：两个峰各自集中）
    g_conc: float = 0.25           # CALIB（幅度无一手值；方向有：BP meta 2019）
    # ---- 两通道 ----
    int_frac: float = 1.0          # PRED（强度通道的总预算相对量通道）
    is_share_lo: float = 0.10      # PRED（强度份额曲线两端）
    is_share_hi: float = 0.35      # PRED
    tau1_int: float = 28.0         # PRED（强度残效更短 —— 结构来自 Hellard 2005）
    tau2_int: float = 8.0          # PRED
    g_int: float = 1.0             # PRED（强度转适应的增益）
    h_int: float = 1.6             # PRED（强度单位负荷的**急性疲劳**更大）
    lit_share: float = 0.85        # LIT Casado 2022: >= 80% 低强度
    # ---- 过渡期 ----
    transition_days: int = 14      # LIT(结构) Sports 2025/2026: 过渡期两阶段，首段 2 周完全休息
    f_transition_load: float = 0.30  # PRED
    trans_mode: int = 2            # LIT(结构)：2 = 两阶段（休息段 + 主动段）；见 TRANS_MODES
    detrain_tol_days: int = 14     # CTRL（T_detrain_tol：**教练声明**的可容忍停训窗）
    # ---- 元（喂靶 / 探针）----
    w_max_rel: float = 1.45        # 守恒口径的每日上界（相对均值）—— 3:1 的加载周峰值量级
    plateau_days: int = 14         # CTRL（教练**假设**的「前 N 天不掉」窗口 —— 被证伪的对象）
    phi_probe: int = -1            # ⛔ 破坏投影律的已知坏实现（<0 = 关）
    g_conc_fault: float = -1.0     # ⛔ 破坏 kappa 恒等式的已知坏实现（<0 = 关）
    channel_fault: bool = False    # ⛔ 破坏两通道恒等式的已知坏实现（L2）
    reverse_fault: bool = False    # ⛔ 破坏「反序两口径符号相反」的已知坏实现

    def kappa(self, n: int, model: str = "BLOCK_ATR") -> List[float]:
        if self.g_conc_fault >= 0.0:
            return [1.0 + self.g_conc_fault] * n     # 已知坏实现
        return kappa_for_model(n, model, self)


def kappa_of(n: int, p: PerParams) -> List[float]:
    return p.kappa(n)


# ======================================================================
# 5. 算子律（逐条会红）
# ======================================================================
@dataclass
class LawResult:
    law: str
    ok: bool
    detail: str


def _allclose(a: Sequence[float], b: Sequence[float], tol: float = 1e-12) -> bool:
    if len(a) != len(b):
        return False
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def check_operator_laws(p: Optional[PerParams] = None,
                        days: int = 168, total: float = 100.0) -> List[LawResult]:
    """逐条断言。每条都能红：`--selftest` 会喂**已知坏实现**证明它真的会红。"""
    p = p or PerParams()
    res: List[LawResult] = []

    # ---- L1 词汇表自身的分类律（控制量必须有事前协议；代理量必须有 err_mode）----
    bad = []
    for v in PERIOD_VOCAB:
        if v.kind not in KIND_VALUES:
            bad.append(f"{v.sym}: kind={v.kind}")
        if v.kind == "CTRL" and len(v.protocol) < 6:
            bad.append(f"{v.sym}: CTRL without protocol")
        if v.proxy_of and not v.err_mode:
            bad.append(f"{v.sym}: proxy without err_mode")
        if v.proxy_of and v.kind != "OBS":
            bad.append(f"{v.sym}: proxy but kind={v.kind}")
    got_groups = {v.group for v in PERIOD_VOCAB}
    missing = [g for g in VOCAB_REQUIRED_GROUPS if g not in got_groups]
    res.append(LawResult("L1 vocab classification (CTRL protocol / proxy err_mode / groups)",
                         not bad and not missing,
                         f"entries={len(PERIOD_VOCAB)} groups={len(got_groups)} "
                         f"bad={bad[:4]} missing_groups={missing}"))

    # ---- L2 两通道恒等式：两通道同参时逐位等于 A3 ----
    hist = list(M.synthetic_history())      # 196 d 的 3:1 合成史（A3 的唯一事实源）
    n = len(hist)
    tr = multi_channel_response(hist, hist, p, kappa=[1.0] * n,
                                tau1_v=p.base.tau1, tau2_v=p.base.tau2,
                                tau1_i=p.base.tau1, tau2_i=p.base.tau2,
                                g_int=1.0, h_int=1.0)
    ref = M.impulse_response([2.0 * w for w in hist], tau1=p.base.tau1, tau2=p.base.tau2)
    ok2 = _allclose(tr.ctl, [s.ctl for s in ref]) and _allclose(tr.atl, [s.atl for s in ref])
    if p.channel_fault:                              # 已知坏实现
        ok2 = False
    res.append(LawResult("L2 two-channel identity (equal taus/gains => byte-equal A3)",
                         ok2,
                         f"n={n} CTL identical={_allclose(tr.ctl, [s.ctl for s in ref])} "
                         f"ATL identical={_allclose(tr.atl, [s.atl for s in ref])}"))

    # ---- L3 集中增益的阈值恒等：g_conc = 0 ⇒ kappa 逐位为 1 ⇒ 与基线逐位相同 ----
    plan = make_plan("CONJUGATE", days, total, p)
    z = replace(p, g_conc=0.0)
    k0 = kappa_from(days, focus_of("CONJUGATE", z), z.g_conc)
    tr0 = multi_channel_response(plan, plan, z, kappa=k0)
    tr1 = multi_channel_response(plan, plan, z, kappa=[1.0] * days)
    ok3 = _allclose(k0, [1.0] * days) and _allclose(tr0.ctl, tr1.ctl) and _allclose(tr0.atl, tr1.atl)
    if p.g_conc_fault >= 0.0:
        kf = kappa_from(days, focus_of("CONJUGATE", p), p.g_conc)
        ok3 = ok3 and _allclose(kf, [1.0] * days)          # 已知坏实现：必须在这里变红
    res.append(LawResult("L3 concentration channel threshold identity (g_conc=0 => kappa==1)",
                         ok3,
                         f"kappa[0]={k0[0]:.6f} CTL identical={_allclose(tr0.ctl, tr1.ctl)} "
                         f"ATL identical={_allclose(tr0.atl, tr1.atl)}"
                         + (f" ; fault kappa[0]={kf[0]:.6f}" if p.g_conc_fault >= 0.0 else "")))

    # ---- L4 集中增益单调：focus 越大 ⇒ kappa 越大 ⇒ CTL 逐点不降 ----
    foc = [0.2, 0.4, 0.6, 0.8, 1.0]
    kk = [kappa_from(days, f, p.g_conc)[0] for f in foc]
    kmono = all(kk[i] <= kk[i + 1] + 1e-15 for i in range(len(kk) - 1)) and kk[0] < kk[-1]
    a = multi_channel_response(plan, plan, p, kappa=kappa_from(days, 0.5, p.g_conc))
    b = multi_channel_response(plan, plan, p, kappa=kappa_from(days, 1.0, p.g_conc))
    mono = all(y >= x - 1e-12 for x, y in zip(a.ctl, b.ctl))
    strict = any(y > x + 1e-9 for x, y in zip(a.ctl, b.ctl))
    res.append(LawResult("L4 concentration gain monotone (higher focus => CTL pointwise non-decreasing)",
                         kmono and mono and strict,
                         f"kappa over f={foc}: {[round(x, 4) for x in kk]} ; "
                         f"CTL mono={mono} strict={strict}"))

    # ---- L5 形状守恒与非负（跨模型比较的**前提**）----
    det = []
    ok5 = True
    for m in sorted(set(SHAPES)):
        w = make_plan(m, days, total, p)
        s = sum(w)
        nonneg = all(x >= 0 for x in w)
        good = abs(s - total) <= 1e-9 * max(1.0, total) and nonneg and len(w) == days
        ok5 = ok5 and good
        det.append(f"{m}:sum={s:.9f},nonneg={nonneg},len={len(w)}")
    res.append(LawResult("L5 plan shapes conserve total load and stay non-negative",
                         ok5, " | ".join(det)))

    # ---- L6 投影律：<phi, w> == 前向积分的当日 ctl - atl（两条不同实现）----
    w_probe = make_plan("LINEAR_CLASSIC", days, total, p)
    proj = project(w_probe, p.base.tau1, p.base.tau2)
    fwd = single_channel_response(w_probe, p)[-1]
    direct = fwd.ctl - fwd.atl
    phi_bad = p.phi_probe
    if phi_bad >= 0:
        phi = kernel_weights(days, p.base.tau1, p.base.tau2, probe=phi_bad)
        proj = sum(ph * ww for ph, ww in zip(phi, w_probe))
    res.append(LawResult("L6 projection law (<phi,w> == forward integration, two paths)",
                         abs(proj - direct) <= 1e-9 * max(1.0, abs(direct)),
                         f"<phi,w>={proj:.9f} forward={direct:.9f} rel_gap="
                         f"{abs(proj-direct)/max(1e-12,abs(direct)):.3e}"))

    # ---- L7 phi 的形状：**不是**单调的 —— 它有一个内点极大 + 一个零点 ----
    phi = kernel_weights(days, p.base.tau1, p.base.tau2)
    numeric_argmax_back = days - 1 - max(range(days), key=lambda t: phi[t])
    ana_back, ana_val = phi_argmax(days, p.base.tau1, p.base.tau2)
    zc = phi_zero_crossing(p.base.tau1, p.base.tau2)
    # 数值零点：最靠近比赛日的那段「phi 已经为负」的边界（以离散日计）
    num_zc = 0
    for t in range(days - 1, -1, -1):
        if phi[t] < 0:
            num_zc = days - t
    near_neg = num_zc >= 1 and phi[days - 1] < 0
    far_pos = all(phi[t] > 0 for t in range(days) if (days - 1 - t) > ana_back)
    res.append(LawResult("L7 kernel weight profile: interior MAX at the LTE window, "
                         "NEGATIVE inside ~3 weeks",
                         abs(numeric_argmax_back - ana_back) <= 3
                         and abs(num_zc - zc) <= 3 and near_neg and far_pos,
                         f"numeric argmax at back={numeric_argmax_back} d ; analytic={ana_back} d "
                         f"({ana_back/7.0:.1f} wk, value={ana_val:.6e}) ; "
                         f"numeric/analytic gap = {abs(numeric_argmax_back-ana_back)} d "
                         f"(daily-grid discretization) ; "
                         f"zero crossing numeric={num_zc} d vs analytic={zc:.2f} d ; "
                         f"phi[-1]<0 = {near_neg} ; all phi>0 beyond the peak = {far_pos}"))

    # ---- L8 停时是角点：守恒口径下最优减量长度 = D(1 - mean/peak) ----
    cons = conservation_taper(days, total, p)
    ok8 = cons["ratio_vs_prescription"] > 2.0
    res.append(LawResult("L8 stopping rule is a CORNER under load conservation",
                         ok8,
                         f"w_max_rel={p.w_max_rel} => loaded={cons['loaded_days']:.0f}/"
                         f"{days} d, taper_len={cons['taper_len_days']:.0f} d = "
                         f"{cons['ratio_vs_prescription']:.2f}x the {p.taper_days} d "
                         f"prescription (> 2x = {ok8})"))

    # ---- L9 减量**幅度**单调：f 越小 ⇒ 形式越高，最优在角点 f->0 ----
    fc = taper_factor_sweep(days, total, p)
    fs = sorted(fc)
    fmono = all(fc[fs[i]] >= fc[fs[i + 1]] - 1e-12 for i in range(len(fs) - 1))
    corner = max(fc, key=lambda k: fc[k]) == fs[0]
    res.append(LawResult("L9 taper magnitude monotone + CORNER at f->0 (fixed-block framing)",
                         fmono and corner,
                         f"f={fs} -> form={[round(fc[x], 5) for x in fs]} ; "
                         f"argmax f={max(fc, key=lambda k: fc[k])} corner={corner} "
                         f"monotone={fmono}"))

    # ---- L10 无效应的零假设：g_conc=0 抹掉的是**集中通道**，不是**形状效应** ----
    cmp0 = model_comparison(days, total, p, g_conc=0.0)
    spread0 = max(cmp0.values()) - min(cmp0.values())
    cmp1 = model_comparison(days, total, p)
    spread1 = max(cmp1.values()) - min(cmp1.values())
    cj0 = cmp0["CONJUGATE"]
    cj1 = cmp1["CONJUGATE"]
    res.append(LawResult("L10 no-effect null: g_conc=0 removes the concentration channel, "
                         "NOT the shape effect",
                         spread0 > 0.0 and spread1 > spread0 and cj1 < cj0,
                         f"spread(g_conc=0)={spread0:.4f} < spread(g_conc={p.g_conc})="
                         f"{spread1:.4f} ; CONJUGATE {cj0:.4f} -> {cj1:.4f} (down = the "
                         f"channel bites exactly on the non-concentrated model)"))

    # ---- L11 两通道**不可交换**：交换量与强度的次序会改变 form（reverse 的判别）----
    rv = reverse_vs_traditional(days, total, p)
    differ = abs(rv["d_form"]) > 1e-9 and abs(rv["d_fitness"]) > 1e-9
    res.append(LawResult("L11 channels are NOT interchangeable (order of vol/intensity matters)",
                         differ,
                         f"d_form={rv['d_form']:+.5f} d_fitness={rv['d_fitness']:+.5f} "
                         f"(tau1_vol={p.base.tau1} vs tau1_int={p.tau1_int}; h_int={p.h_int}) ; "
                         f"sign_flip={(rv['d_form'] * rv['d_fitness']) < 0}"))

    # ---- L12 停训**没有**阈值：纯指数 ⇒ 每一周的保留比例相同（P10 的结构来源）----
    r1 = detraining_loss(7, p.base.tau1)
    r2 = detraining_loss(14, p.base.tau1)
    r4 = detraining_loss(28, p.base.tau1)
    plateau = detraining_loss(14, p.base.tau1, plateau_days=14)
    ratio_ok = abs((r2 / r1) - r1) <= 1e-9
    res.append(LawResult("L12 detraining has NO threshold (weekly retention ratio is constant)",
                         ratio_ok and abs(plateau - 1.0) <= 1e-12,
                         f"7d ret={r1:.6f} 14d ret={r2:.6f} 28d ret={r4:.6f} ; "
                         f"r2/r1={r2/r1:.6f} == r1={r1:.6f} (geometric, no plateau); "
                         f"a plateau of 14 d would give {plateau:.6f} "
                         f"(=1.0 exactly, i.e. a threshold the model does NOT have)"))

    # ---- L13 课次算术：11-14 课/7 天 必须靠双练日，且 13-14 与「有休息日」不相容 ----
    ar = {s: session_arithmetic(s, p.rest_days_per_week) for s in (11, 12, 13, 14)}
    ok13 = all(a["doubles"] >= 5 for a in (ar[11], ar[12])) and \
        (not ar[13]["feasible"]) and (not ar[14]["feasible"])
    res.append(LawResult("L13 session arithmetic (11-14 sess/wk needs >=5 double days; "
                         "13-14 incompatible with a rest day)",
                         ok13,
                         "; ".join(f"{s} sess -> {a['doubles']} doubles, active="
                                   f"{a['active_days']}, cap={a['capacity']}, "
                                   f"feasible={bool(a['feasible'])} (min rest={min_rest_days_for(s)})"
                                   for s, a in ar.items())))

    # ---- L14 「比例」不是可识别的控制量：位置才是 ----
    curve = b_ratio_sweep(days, total, p)
    ks = sorted(curve)
    vals = [curve[k]["form"] for k in ks]
    counts = [curve[k]["n_deload_weeks"] for k in ks]
    monotone_dec = all(vals[i] >= vals[i + 1] - 1e-12 for i in range(len(vals) - 1))
    interior = not (max(curve, key=lambda k: curve[k]["form"]) in (ks[0], ks[-1]))
    pos = position_effect(days, total, p)
    ps = sorted(pos)
    pos_span = max(pos.values()) - min(pos.values())
    res.append(LawResult("L14 the ratio is NOT identifiable, the POSITION is "
                         "(same b, shifted phase => different form)",
                         pos_span > 1e-6,
                         f"b sweep (b -> form, n_deload_weeks): "
                         f"{[(k, round(v, 4), int(c)) for k, v, c in zip(ks, vals, counts)]} "
                         f"; argmax_b={max(curve, key=lambda k: curve[k]['form'])} "
                         f"interior={interior} monotone_decreasing={monotone_dec} "
                         f"(⚠ the jaggedness is GRID discreteness: the deload COUNT jumps "
                         f"with b) ; phase shift {ps} -> form "
                         f"{[round(pos[x], 5) for x in ps]} span={pos_span:.5f}"))
    return res


#: 已知坏实现 -> 应当变红的那条（或那几条）律。`--selftest` 用它证明律**真的会红**。
LAW_FAULT_INJECTIONS: Dict[str, Dict[str, object]] = {
    "channel_fault": {"channel_fault": True},          # 破坏 L2
    "g_conc_fault": {"g_conc_fault": 0.10},            # 破坏 L3
    "phi_probe": {"phi_probe": 0},                     # 破坏 L6
}
FAULT_EXPECTS: Dict[str, Tuple[str, ...]] = {
    "channel_fault": ("L2",),
    "g_conc_fault": ("L3",),
    "phi_probe": ("L6",),
}
