# -*- coding: utf-8 -*-
"""前向影子门禁 —— **纯函数，不接生产路径**（2026-09-24）。

## 为什么要有这个模块

总账「六行决定表」第 6 行：**前向影子的实现 = D5 逻辑门禁的前置**。
而 **前向影子**（设计文档 v15 §5.5）本身是一个完整子系统：**数据管道 · 悲观填充 · 涨停判定 · 三值判决 · 阈值**。

⚠ **本模块只做其中【最小可判】的那一块：三值判决 + 阈值** ——
**纯计算、无 I/O、可喂靶**。⛔ **数据接入 / 填充规则 / 涨停判定都不在这里**（见文末「未做」）。

## ⚠⚠ 三条必须写进代码的约束（都是实测换来的）

**① 单位必须是【观测数】，⛔ 不是日历月。**
   MinTRL 原文逐字：*"expressed in terms of **number of observations**, not annual or calendar terms"*。
   ⚠ 而 24 个月**只是一个兜底下界**（且要**按该因子的频率**折算：日频≈484 · 周频≈104 · 月频 24）。
   ⇒ 本模块的入参**一律是观测数**；换算函数单独一个，⛔ 不把月份混进判据。

**② `C_upper` 必须由调用方传入，⛔ 本模块不提供默认值。**
   ⇒ D1 的结论：**`C_upper` 的"族"由【配置】决定，不由代码决定** —— 实测
      `src/agent/orchestrator.py:258` 是 `provider=llm_cfg.get("provider", "deepseek")`，
      ⇒ 配置可指向任意 provider ⇒ **不同 provider 的 `C_upper` 差 7 个月以上**
      （`qwen2.5-3b` = 2024-09-17 · `qwen-turbo-2025-04-28` = 2025-04-28）。
   ⇒ ⚠ **把 2024-09-17 硬编码进来，等于假设"配置永不改变"** —— 而那假设**不会被任何仪表看着**。

**③ 三值，不是二值。**
   观测 < 阈值 ⇒ **「未定」**，⛔ **不是拒绝**。
   ⚠ 依据（`docs/_digest/verify-temporal-gate.md`）：**12 个月窗口下 FNR = 83–95%**
      （`FNR = 1 − Φ(ICIR·√T − z_crit)`）⇒ **短窗口下"不显著"是【预期结果】，不是证据**。
   ⚠ 而本项目**自己早就写对了**：`scripts/prereg_flow_chase_correction.py` 逐字
      「未来交易日 <466(main) ⇒ **只记录不判定**」。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum


class Verdict(str, Enum):
    PASS = "通过"          # 可进生产池
    UNDECIDED = "未定"     # ⚠ 只记录，不判定 —— ⛔ 不是拒绝
    REJECT = "拒绝"


# ⚠ 每个交易日 / 周 / 月的观测数（**供折算用，⛔ 不是判据本身**）
OBS_PER_MONTH = {"D": 242 / 12, "W": 52 / 12, "M": 1.0}

# ⚠⚠ 2026-09-24 修（**自查抓到的真 bug**）：原为单尾 1.6449，与证据页的「7.8 年」**口径不同**。
#   证据页（`docs/_digest/verify-temporal-gate.md`）用的是**双尾 z=1.96**：
#     `(z_crit + z_pow)² = (1.96 + 0.8416)² = 7.85` ⇒ **7.8 年** ✔ 与它的数吻合。
#   ⇒ 统一到**双尾**，并把口径写在这里（⚠ 「翻转必须锁同一口径」的教训）。
Z_CRIT_95 = 1.959963984540054   # ⚠ **双尾** 5%（= 单尾 2.5%）—— 与证据页 7.8 年同口径


@dataclass(frozen=True)
class ShadowInput:
    """一个候选的**前向影子**观测摘要。⚠ 全部由调用方给，本类不猜。"""
    symbol: str
    c_upper: str                 # ⚠⚠ D1 的知识窗上界（ISO 日期）。**无默认值** —— 见模块 docstring ②
    freq: str                    # "D" | "W" | "M"
    obs: int                     # ⚠ **前向观测数**（单位=观测数，见①）
    ic: float | None             # 前向 IC（⚠ None = 还没算）
    direction_agrees: bool | None  # 方向是否与预注册一致（None = 判不了）
    calendar_floor_months: int = 24   # ⚠ 兜底下界（⚠ 不是统计判据）

    def __post_init__(self) -> None:
        if not self.c_upper:
            raise ValueError(
                f"{self.symbol}: c_upper 必填 —— ⚠ D1 的结论是「它由【配置】决定，"
                "不由代码决定」⇒ 本模块**故意不提供默认值**（硬编码 = 假设配置永不改变）")
        if self.freq not in OBS_PER_MONTH:
            raise ValueError(f"{self.symbol}: freq 必须是 {sorted(OBS_PER_MONTH)}（实得 {self.freq!r}）")
        if self.obs < 0:
            raise ValueError(f"{self.symbol}: obs 不能为负（实得 {self.obs}）")


def calendar_floor_obs(months: int, freq: str) -> float:
    """把「N 个月」按**因子频率**折算成观测数。

    ⚠ **这是本模块唯一允许出现"月"的地方** —— 折算是【口径转换】，⛔ 不是判据。
    ⚠ 折算后**必须用观测数比较**（见模块 docstring ①）。
    """
    if freq not in OBS_PER_MONTH:
        raise ValueError(f"freq 必须是 {sorted(OBS_PER_MONTH)}（实得 {freq!r}）")
    if months < 0:
        raise ValueError(f"months 不能为负（实得 {months}）")
    return months * OBS_PER_MONTH[freq]


def min_obs_required(icir_ann: float, freq: str,
                     z_crit: float = Z_CRIT_95, power: float = 0.80) -> int:
    """达到给定检验力所需的**观测数**（MinTRL 族）。

    ⚠⚠ **本函数是【近似】，不是 Bailey–López de Prado 的 MinTRL 原式** ——
      原式还要 skew / kurt 与非正态修正，**而那些本项目没有标定**。
      ⇒ ⚠ **诚实标注：本式只用来"排序候选用"，⛔ 不用来下"通过/拒绝"的判决**
        （判决见 `judge()`，它用的阈值由调用方给定口径）。

    `t = ICIR_ann × √T年` ⇒ 要 `t ≥ z_crit + z_power` ⇒ **`T年 = ((z_crit+z_power)/ICIR_ann)²`**
    ⇒ **观测数 `n = T年 × per_year`**（⚠ `per_year` 由【频率】决定）。
    ⚠ 口径：`z_crit` 默认 **双尾** 1.96 —— 与证据页「ICIR 1.0 ⇒ 需 **7.8 年**」同口径
      （`(1.96 + 0.8416)² = 7.85` ✔）。
    """
    if freq not in OBS_PER_MONTH:
        raise ValueError(f"freq 必须是 {sorted(OBS_PER_MONTH)}（实得 {freq!r}）")
    if icir_ann <= 0:
        raise ValueError(f"icir_ann 必须 >0（实得 {icir_ann}）—— ⚠ 否则所需观测数无穷")
    z_pow = {0.80: 0.8416212335729143, 0.90: 1.2815515655446004}.get(power)
    if z_pow is None:
        raise ValueError(f"power 只支持 0.80 / 0.90（实得 {power}）")
    per_year = OBS_PER_MONTH[freq] * 12
    # ⚠⚠⚠ 2026-09-24 **订正（订正的是我自己的一个假发现）**：
    #   本节初版写「原式多乘了一个 per_year ⇒ 放大约 20×」—— ⚠ **那是错的。**
    #   实测：`((z·√per_year)/icir)²` 与 `(z/icir)² × per_year` **代数恒等** ⇒
    #     「旧 n=74」与「新 n=95」的差 **只来自 z 的口径**（单尾 1.6449 vs 双尾 1.96），
    #     ⛔ **不是量纲错**（6.18 年 vs 7.85 年，各自自洽）。
    #   ⚠ **我当时的 1496 是怎么来的**：我在**手算**里把 `per_year` 当成 **242**（日频值）去套**月频**。
    #     ⇒ ⚠ **错在【我的手算】，不在代码。** ⇒ 教训：**"抓到 bug"之前，先用自己的代码跑一遍那个数。**
    #   ✅ **本次真正有价值的改动 = 口径统一（单尾 → 双尾）**，与证据页「7.8 年」对齐。
    t_years = ((z_crit + z_pow) / icir_ann) ** 2
    n = t_years * per_year
    return int(math.ceil(n))


def judge(x: ShadowInput, threshold_obs: int) -> tuple[Verdict, str]:
    """**三值判决**（⚠ 本模块的核心）。

    ⚠ 三值而非二值 —— 依据见模块 docstring ③（12 个月 FNR 83–95%）。

    | 观测 | 处置 |
    |---|---|
    | `≥ threshold` 且方向一致且 IC 显著 | **通过** |
    | `≥ threshold` 且（方向相反 或 IC 不显著）| **拒绝** |
    | `< threshold` **或方向判不了** | ⚠ **未定**（只记录）|

    ⚠ `threshold_obs` **由调用方给**（= `max(MinBTL 观测数, 24 个月折算观测数)`）
      ⇒ 本函数**不做那个 max**，因为"用哪个 MinBTL 口径"是**上游的决定**，不是本模块的。
    """
    if threshold_obs <= 0:
        raise ValueError(f"threshold_obs 必须 >0（实得 {threshold_obs}）")

    if x.obs < threshold_obs:
        return (Verdict.UNDECIDED,
                f"前向观测 {x.obs} < 阈值 {threshold_obs} ⇒ ⚠ **未定**"
                f"（⚠ 短窗口下不显著是【预期】，不是证据 —— 12 个月 FNR 83–95%）")
    if x.direction_agrees is None:
        return (Verdict.UNDECIDED,
                f"观测 {x.obs} 够，但**方向判不了** ⇒ ⚠ **未定**（⛔ 不拿'判不了'当'不一致'）")
    if not x.direction_agrees:
        return (Verdict.REJECT,
                f"观测 {x.obs} ≥ 阈值 {threshold_obs}，但**方向与预注册相反** ⇒ 拒绝")
    if x.ic is None:
        return (Verdict.UNDECIDED,
                f"观测 {x.obs} 够、方向一致，但 **IC 未算** ⇒ ⚠ **未定**")
    if x.ic <= 0:
        return (Verdict.REJECT,
                f"观测 {x.obs} ≥ 阈值、方向一致，但 **前向 IC = {x.ic:.4f} ≤ 0** ⇒ 拒绝")
    return (Verdict.PASS,
            f"观测 {x.obs} ≥ 阈值 {threshold_obs} · 方向一致 · 前向 IC = {x.ic:.4f} > 0 ⇒ 通过")


# ─────────────────────────────────────────────────────────────────────
# ⚠ 本模块**未做**的（设计文档 v15 §5.5 里属于前向影子的其它部分）
#
#   ① **数据接入**：从哪读前向观测、怎么落库 —— 未做
#   ② **悲观填充**（买按不利上界 / 卖按不利下界）—— 未做
#   ③ **涨停日按未成交、不计观测**（⚠ 实测基础发生率 1.12% / 流动性子集 1.67%）—— 未做
#   ④ **剔除 >15% 报告 / >30% 审查** —— 未做
#   ⑤ **D5 的挂载点** —— ⚠ 本模块**没有消费者**：D5 逻辑门禁要挂的正是"前向影子入口"，
#        而那要等本模块②③做完、且**用户点头**（属行为变更）。
#
# ⇒ ⚠ **本模块当前对线上行为的影响 = 零**（未接线）。这一句是有意的，见准则 14。
# ─────────────────────────────────────────────────────────────────────
