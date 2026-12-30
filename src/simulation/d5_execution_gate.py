# -*- coding: utf-8 -*-
"""D5 执行层门禁 —— **纯函数，不接生产路径**（2026-09-24 · ⭐ 2026-10-01 改【三值】产出）。

## 为什么要有这个模块

设计文档 `docs/design-llm-factor-5layer-20260923.md` §5.4 定了 D5 三条判据，
**而它们此前只存在于纸上**。本模块是**最小可判的实现**：**纯计算、无 I/O、可喂靶**。

⚠⚠ **本模块【不接任何生产路径】** —— 它不被 `orchestrator` / `paper_broker` / `trading_daemon`
   任何一处调用。⇒ **它的存在不会改变线上行为**（准则 14：改了文件 ≠ 行为变了）。
   接入是**另一步**，且属交易路径，需用户点头。

## 三条判据（设计文档 §5.4 原文口径）

| 判据 | 规则 | 门禁 |
|---|---|---|
| ① 参与率上限 | `计划量 ≤ P_max × V_tradable` | 超限拒绝 |
| ② 冲击成本 | `impact = sigma_eta * sqrt(Q / V_tradable)` | 扣后日收益均值 <0 拒绝 |
| ③ 可成交量折算后边际夏普 | 按截断量重算 | ≤0 拒绝 |

## ⭐⭐ 产出是【三值】，⛔ 不是布尔（2026-10-01 改；依据 `docs/d5-execution-gate-spec.md` §六）

> 设计文档逐字：「产出必须是【三值】+ 标明拒的是哪个口径 —— 否则**正面撞上过度证伪标准②
> 『执行墙偷换』**」。

**为什么必须是三值**：本模块**结构上判不了全部三条** —— ② 的门禁要「扣后日收益**均值**」、
③ 要「组合层折算后的边际夏普」，**两者都是横截面/时序统计量，本模块拿不到**（设计文档 §八.4
自己写着「组合层不在 D5 里」）。⇒ 用布尔表达，**「没判」会被静默折成「通过」或「拒绝」**：

| 折叠 | 后果 |
|---|---|
| 未判 ⇒ **通过** | 买不到的东西进了前向影子 ⇒ **污染时间门禁的输入** |
| 未判 ⇒ **拒绝** | 「买不到」被记成「**因子不成立**」⇒ **执行层问题记成研究结论** |

⇒ 第三态 `UNKNOWN`（**未知 / 不可判**）**必须存在，且必须可达**。

### 折叠律（Kleene 三值，§6 的「有拒绝⇒拒绝；否则有未判⇒未知；否则⇒通过」）

```text
fold([FAILED, ...anything]) == REJECT      # 不知道【不是】否，⛔ 它洗不掉已知的拒绝
fold([PASSED, UNJUDGED])    == UNKNOWN     # ⛔ 也不许被洗成 PASS
fold([PASSED, PASSED, PASSED]) == PASS
```

### 三种处置（⚠ 判决对象 ≠ 放行命令）

| 裁定 | 处置 |
|---|---|
| `PASS` | 可进前向影子 |
| `REJECT` | **不进**影子 + 进**执行层观察池**（⚠ ⛔ **不是失败库** —— 见下 `RejectKind`）|
| `UNKNOWN` | **挂起**：不进影子、不进观察池、⛔ 不进失败库（fail-closed）|

⚠ **放行走 `require_pass()`**：它**在 `UNKNOWN` 上抛异常** —— ⛔ 没有任何一条通路能把
  「未知」当成「通过」（那正是布尔接口的老病）。

## ⛔ 本模块**结构上不能**判「因子不成立」

`RejectKind` **故意没有** `FACTOR_INVALID` 这个成员（有测试守着）。理由逐字是设计文档 §二：
**「『不可交易』与『因子不成立』是两件事」** ⇒ 把前者写进失败库 = **把执行层问题记成研究结论**。
⇒ ⭐ 与其写一条注释求人别这么读，不如**让那个结论在类型里不存在**。

## ⚠⚠ 两条**必须写进代码**的设计约束（否则会重犯已实测过的错）

**① 命名 `sigma_eta`，⛔ 不得 `eta`** —— 因为**标定出来的量是【乘积】`σ×η`，不是 η 单独**。
   ⚠ 若叫 `eta`，调用方会顺手写 `sigma_daily * eta * sqrt(...)` ⇒ **σ 被乘两次**。
   ⇒ 本模块**只接受 `sigma_eta` 这一个参数**，**函数签名里没有 `sigma_daily`** —— **用签名防住它**。

**② `sigma_eta` 必须由调用方传入，⛔ 本模块不提供默认值** —— 因为
   `docs/_digest/verify-d5-exec.md` 实测：**本项目内不可点识别**（`exec_orders` 只有 26 行、
   全是国债逆回购 GC001；minute_bars 朴素回归复现不出 c≈1）。
   ⇒ ⚠ **硬编码一个 0.10 会让这个模块"看起来在工作"**（正是 `paper_broker.py:81` 那个休眠常数的形状）。
   ⇒ **没有标定值就跑不了**，这是**有意的**。

## ⭐⭐ 给进去的必须是【上界】，⛔ 不是点估计（2026-10-01 新增，**用类型防住**）

设计文档 §四逐字：「**能给的是上界不是点**：tick-rule 把信息驱动的价变也算成冲击 ⇒
**系统性高估** ⇒ 对成本闸门是**保守正确方向**」。

⇒ ⭐ 本模块**只接受 `UpperBound` 这一个类型**（⛔ 裸 float 传不进来、⛔ 也没有「点估计」这个类型）。
   **为什么不靠注释**：注释不会变红，而**签名会**。这与上面 ① 是同一种防法（「让签名防住它」）。

⚠ **方向别读反**：`sigma_eta` 高估 ⇒ impact 高估 ⇒ **更容易拒绝** ⇒
   **`REJECT` = 「可能没问题，但证不出来」**（⛔ 不是「因子不行」）；**`PASS` = 「最坏情况也还行」**。
   ⚠ 这个**不对称**写在裁决对象里（`Reject.kind`），⛔ 不留在文档里等人读。

## ⚠ 已知的"定位"（设计文档 §5.4 ①）

`P_max = 10%` 是**任意切点**，且本项目参与率比它低**约三个数量级** ⇒ **它当前【不触发】**。
⚠ **实测（2026-10-01，⚠ 时点量）**：`stock_daily.amount` 最近 **60 个交易日**逐日中位数的中位数
   = **9,690 万元**；单票 **1 万元** ⇒ 参与率 ≈ **0.0103%** ⇒ 比 `P_max=10%` 低约 **970 倍**。
   ⚠ **订正**：本节旧文写「低约 400 倍」—— 那个数是拿**原 5–20% 区间的下沿 5%** 比的
   （5%/0.0128% ≈ 390），⛔ 不是拿 10% 比；且它用的成交额中位数是 **09-23 的 7,831 万**。
⇒ 本模块把它标为 **「规模保护」**：
   **触发即意味着资金量级已变化** —— ⚠ **不是"没有约束"，是"约束的是另一件事"**。
⇒ ⭐ 这个「当前量级下不约束」**不靠注释证明**，靠 `locate_participation()` **跑出来**
   （见 `tests/test_d5_execution_gate.py::test_scale_protection_never_triggers_at_real_money_scale`）。
"""

from __future__ import annotations

import enum
import math
from dataclasses import dataclass, field

# ⚠ 任意切点（设计文档 §5.9 阈值来源清单已登记）。⛔ 它不是"校准过的值"。
P_MAX_DEFAULT = 0.10


# ───────────────────────── 三值的词汇表 ─────────────────────────

class Criterion(enum.Enum):
    """三条判据的**口径名**。⚠ 「标明拒的是哪个口径」靠的就是它。"""
    PARTICIPATION = "① 参与率上限"
    IMPACT = "② 冲击成本"
    NET_SHARPE = "③ 折算后边际夏普"


class Status(enum.Enum):
    """⭐ **每条判据自己也是三值** —— 缺了「未判」，整条的第三态就无处可来。"""
    PASSED = "passed"
    FAILED = "failed"
    UNJUDGED = "unjudged"        # 本层判不了：输入属组合层（设计文档 §八.4）


class Outcome(enum.Enum):
    """⭐ 整条裁决的三值。⚠ `UNKNOWN` **既不是**通过**也不是**拒绝。"""
    PASS = "pass"
    REJECT = "reject"
    UNKNOWN = "unknown"


class RejectKind(enum.Enum):
    """⚠ **拒绝的语义** —— 同一句「拒绝」在不同判据下**根本不是一件事**。

    ⛔ **故意没有 `FACTOR_INVALID`**：本模块判的是**执行层**，结构上判不了「因子不成立」
      （设计文档 §二逐字「『不可交易』与『因子不成立』是两件事」）。
      ⇒ ⭐ 不是"注释里求人别这么读"，是**那个结论在类型里不存在**。
    """
    # ① 触发 = **资金量级已变化**（设计文档 §五）。⛔ 不是"今天很危险"。
    SCALE_PROTECTION_TRIGGERED = "scale_protection_triggered"
    # ② 上界下扣完成本后仍不达标 ⇒ **可能没问题，但证不出来**（保守方向）。
    NOT_PROVABLY_ADMISSIBLE = "not_provably_admissible"
    # ③ 折算后边际夏普 ≤0 ⇒ 这一条是**实的**判决，⛔ 不是"证不出来"。
    NEGATIVE_AFTER_COST = "negative_after_cost"
    # ② 的量级 sanity：impact 作为**价格比例** ≥100% 不可能 ⇒ 输入坏了，不是标的坏了。
    IMPLAUSIBLE_MAGNITUDE = "implausible_magnitude"


class UpperBoundBasis(enum.Enum):
    """⭐ **这个上界是怎么来的** —— 设计文档 §三 的参数来源表就是这两行。"""
    CALIBRATED = "calibrated"     # 本项目标定出来的上界（回归 β / 90% 分位）
    FALLBACK = "fallback"         # ⚠ **非标定值**：0.08（文献上界）× 1.25（⚠ 1.25 任意切点）


@dataclass(frozen=True)
class UpperBound:
    """⭐ 冲击系数**只能以「上界」的身份进入本模块**（设计文档 §四）。

    ⚠ 为什么不是 `float`：因为 `float` **不带方向** —— 而本模块的全部推理都建立在
      「这个数**系统性高估**」之上（拒绝=保守正确、通过=强结论）。⚠ 方向丢了，结论就反了。

    ⚠ 为什么**没有** `PointEstimate` 这个类型：本项目内**不可点识别**（§八.1）⇒ 造一个
      传不进来的类型 = 死代码。⚠ 若将来真有通用调用方要传点估计 ⇒ **另立一个类型，
      ⛔ 且不许传进本闸门**（点估计会破坏「保守方向」这条全部推理的前提）。
    """
    value: float
    basis: UpperBoundBasis

    def __post_init__(self) -> None:
        if not isinstance(self.basis, UpperBoundBasis):
            raise ValueError(
                f"UpperBound.basis 必须是 UpperBoundBasis（实得 {self.basis!r}）"
                " —— ⚠ 上界的【来源】必须声明：标定值与非标定兜底值不是一回事")
        if not (isinstance(self.value, float) and math.isfinite(self.value) and self.value > 0):
            raise ValueError(f"UpperBound.value 必须是有限正数（实得 {self.value!r}）")


# ───────────────────────── 输入 ─────────────────────────

@dataclass
class D5Input:
    """一只候选当日的执行层输入。⚠ 所有量都**必须由调用方给**，本类不猜。"""
    symbol: str
    price: float                 # 参考价
    planned_qty: float           # 计划量（股）
    v_tradable: float            # 可成交量（股）= min(V_actual, V_limit)
    sigma_eta: UpperBound        # ⚠⚠ 乘积 σ×η 的**上界**（⛔ 裸 float 传不进来）
    p_max: float = P_MAX_DEFAULT

    def __post_init__(self) -> None:
        # ⚠ 默认拒绝：缺值/非正/非法一律不许"静默通过"
        if not (self.v_tradable > 0):
            raise ValueError(f"{self.symbol}: v_tradable 必须 >0（实得 {self.v_tradable}）")
        if not isinstance(self.sigma_eta, UpperBound):
            raise ValueError(
                f"{self.symbol}: sigma_eta 必须是 UpperBound（实得 {type(self.sigma_eta).__name__}）"
                " —— ⚠ 本模块不提供默认值，因为在没有真实成交的世界里它不可点识别；"
                "而凡是给进来的，只接受【上界】：高估 ⇒ 拒绝偏保守、通过是强结论；"
                "点估计不带方向 ⇒ 会把结论方向弄反")
        if not (0 < self.p_max <= 1):
            raise ValueError(f"{self.symbol}: p_max 必须在 (0,1]（实得 {self.p_max}）")


# ───────────────────────── ① 的唯一定义（⛔ 不许写第二遍）─────────────────────────

@dataclass(frozen=True)
class Participation:
    """⭐ 参与率的**定位**结果 —— ① 的谓词在整个仓里**只有这一处定义**。

    ⚠ `constrains` 是**导出**的（`multiple > 1`），⛔ **不存**：存一个布尔会与阈值、
      与数据版本**脱钩**（阈值一改，那个存下来的布尔就开始撒谎）。

    ⚠ **等号方向**：门禁规则是 `计划量 > P_max × V` 才拒 ⇒ **正好等于上限【不拒】**。
      ⇒ `constrains = multiple > 1`（⛔ 不是 `>= 1`）。
    """
    notional: float              # 单票计划金额
    tradable_notional: float     # 该票当日可成交金额
    limit_pct: float             # P_max

    @property
    def ratio(self) -> float:
        return self.notional / self.tradable_notional

    @property
    def multiple(self) -> float:
        """实际参与率是上限的几倍。⚠ <1 = 余量（本项目当前 ≈ 1/400）。"""
        return self.ratio / self.limit_pct

    @property
    def constrains(self) -> bool:
        """⭐ 它**当前是否真的在约束**。⚠ 触发即意味着**资金量级已变化**。"""
        return self.multiple > 1.0


def locate_participation(notional: float, tradable_notional: float,
                         limit_pct: float = P_MAX_DEFAULT) -> Participation:
    """① 的**定位判据**（设计文档 §5.4）：问「这条上限**当前**约束不约束」。

    ⚠ 它返回**一个对象而不是一个布尔** —— 因为「不约束」有两个完全不同的来源：
      **余量很大**（本项目当前 ≈ 1/400）vs **判据被改坏了**。⭐ 只有 `multiple` 分得开它们。

    ⚠ 非法输入**抛异常**（⛔ 不是返回 `constrains=False`）：`V_tradable=0` 时参与率
      **无穷大**，把它折成「不约束」= 让最该拦的那一脚静默通过（准则：默认拒绝）。
    """
    if not (isinstance(tradable_notional, float) and math.isfinite(tradable_notional)
            and tradable_notional > 0):
        raise ValueError(
            f"tradable_notional 必须是有限正数（实得 {tradable_notional!r}）"
            " —— ⚠ 可成交额为 0 时参与率无定义，⛔ 不许当成「不约束」")
    if not (isinstance(notional, float) and math.isfinite(notional) and notional >= 0):
        raise ValueError(f"notional 必须是有限非负数（实得 {notional!r}）")
    if not (0 < limit_pct <= 1):
        raise ValueError(f"limit_pct 必须在 (0,1]（实得 {limit_pct}）")
    return Participation(notional=notional, tradable_notional=tradable_notional,
                         limit_pct=limit_pct)


# ───────────────────────── 裁决对象 ─────────────────────────

@dataclass(frozen=True)
class Reject:
    """一笔拒绝：**哪个口径** + **什么语义** + 话。⚠ 三件缺一不可。"""
    criterion: Criterion
    kind: RejectKind
    detail: str


def fold(statuses) -> Outcome:
    """⭐ Kleene 折叠：**拒绝压倒一切；未判次之；全过才算过**。

    ⚠ 两条都别读反：`[FAILED, UNJUDGED] ⇒ REJECT`（不知道洗不掉已知的否）；
      `[PASSED, UNJUDGED] ⇒ UNKNOWN`（⛔ 缺判据**不许**被当成通过）。
    """
    st = list(statuses)
    if any(s is Status.FAILED for s in st):
        return Outcome.REJECT
    if any(s is Status.UNJUDGED for s in st):
        return Outcome.UNKNOWN
    return Outcome.PASS


@dataclass
class D5Verdict:
    """⚠ ⛔ **没有 `passed` 布尔** —— 它是把「未知」静默折成二值的入口（见模块头）。

    ⚠ 要放行走 `require_pass()`：它在 `UNKNOWN` 上**抛异常**。
    """
    symbol: str
    criteria: dict[Criterion, Status]
    rejects: list[Reject] = field(default_factory=list)
    unjudged: dict[Criterion, str] = field(default_factory=dict)
    fill_qty: float = 0.0        # 按参与率截断后的成交量
    impact: float = 0.0          # 冲击成本（占价格比例）
    basis: UpperBoundBasis | None = None   # ⚠ 这次用的上界是哪来的
    detail: dict = field(default_factory=dict)

    @property
    def outcome(self) -> Outcome:
        """⭐ 三值裁决 —— **导出**的，所以它不可能与 `criteria` 不一致。"""
        return fold(self.criteria.values())

    @property
    def reject_kinds(self) -> list[RejectKind]:
        return [r.kind for r in self.rejects]


class Indeterminate(Exception):
    """⚠ 放行被拒：**裁决不是 PASS**（可能是 REJECT，也可能是 **UNKNOWN**）。"""


def require_pass(v: D5Verdict) -> D5Verdict:
    """**唯一的放行命令**：非 `PASS` 一律抛。

    ⚠ 为什么要有它（而不是让调用方读 `.outcome`）：本模块的第一条病就是
      「**二值接口让『没判』看起来像『判过了』**」。⇒ 放行必须是**一个会抛的动作**，
      ⛔ 不是一次**读**（读到的 `UNKNOWN` 太容易被顺手当成"没拒绝"）。
    """
    if v.outcome is not Outcome.PASS:
        raise Indeterminate(
            f"{v.symbol}: 裁决 = {v.outcome.value}，⛔ 不是 PASS ⇒ 不许放行"
            f"（拒绝 {len(v.rejects)} 笔：{[r.criterion.value for r in v.rejects]}；"
            f"未判：{[c.value for c in v.unjudged]}）")
    return v


# ───────────────────────── 判据 ─────────────────────────

def d5_gate(x: D5Input) -> D5Verdict:
    """判 ① 与 ②，③ **留作未判**（⚠ 它要组合层，本模块拿不到）。

    ⚠ **本函数不做任何 I/O、不读库、不联网** —— 纯计算，可喂靶。

    ⚠⚠ 注意它的**正常返回值是 `UNKNOWN`**（因为 ③ 还没判）—— ⛔ 不是 `PASS`。
      要拿 `PASS` 必须先经 `d5_pass_from_net_return()` **和** `d5_pass_from_sharpe()`
      把两条组合层判据喂进来。这是**有意的**：本模块**自己判不出「可执行」**。
    """
    criteria: dict[Criterion, Status] = {}
    rejects: list[Reject] = []
    unjudged: dict[Criterion, str] = {}

    # ① 参与率上限 —— ⚠ 谓词只有一处定义（locate_participation），⛔ 不在这里重写
    part = locate_participation(x.price * x.planned_qty,
                                x.price * x.v_tradable, x.p_max)
    cap = x.p_max * x.v_tradable
    if part.constrains:
        criteria[Criterion.PARTICIPATION] = Status.FAILED
        rejects.append(Reject(
            Criterion.PARTICIPATION, RejectKind.SCALE_PROTECTION_TRIGGERED,
            f"① 参与率超限: 计划 {x.planned_qty:.0f} > {x.p_max:.0%}×{x.v_tradable:.0f}"
            f"={cap:.0f} 股（⚠ P_max={x.p_max:.0%} 是【任意切点】；"
            f"实际参与率是上限的 {part.multiple:.3g} 倍）"))
    else:
        criteria[Criterion.PARTICIPATION] = Status.PASSED
    fill = min(x.planned_qty, cap)

    # ② 冲击成本 —— ⚠ 公式里【只有】 sigma_eta，⛔ 不得再乘 sigma_daily
    impact = (x.sigma_eta.value * math.sqrt(fill / x.v_tradable)) if fill > 0 else 0.0
    if impact >= 1.0:
        # ⚠ 这条是**量级 sanity**（impact 是价格比例，≥100% 不可能）⇒ 是**输入坏了**
        criteria[Criterion.IMPACT] = Status.FAILED
        rejects.append(Reject(
            Criterion.IMPACT, RejectKind.IMPLAUSIBLE_MAGNITUDE,
            f"② 冲击成本量级不可能: impact={impact:.4f} ≥1（占价格比例不可能≥100%）"
            " —— ⚠ 这判的是【输入】坏了，⛔ 不是标的不好"))
    else:
        # ⚠ ② 的**门禁**逐字是「扣后日收益均值 <0 拒绝」⇒ 那是个**序列统计量**，
        #   本模块拿不到 ⇒ **未判**（⛔ 不许拿"impact 算出来了"冒充"② 判过了"）
        criteria[Criterion.IMPACT] = Status.UNJUDGED
        unjudged[Criterion.IMPACT] = (
            "② 的门禁是「扣后日收益【均值】<0」，属序列统计量 ⇒ 需 d5_pass_from_net_return() 注入")

    # ③ 可成交量折算后边际夏普（⚠ 见 d5_pass_from_sharpe：组合层不在本模块里）
    criteria[Criterion.NET_SHARPE] = Status.UNJUDGED
    unjudged[Criterion.NET_SHARPE] = (
        "③ 的输入（折算后边际夏普）属组合层 ⇒ 需 d5_pass_from_sharpe() 注入")

    return D5Verdict(symbol=x.symbol, criteria=criteria, rejects=rejects,
                     unjudged=unjudged, fill_qty=fill, impact=impact,
                     basis=x.sigma_eta.basis,
                     detail={"cap_qty": cap, "participation_ratio": part.ratio,
                             "participation_multiple": part.multiple,
                             "sigma_eta": x.sigma_eta.value})


def d5_pass_from_net_return(mean_net_return: float, verdict: D5Verdict) -> D5Verdict:
    """② 的经济学那半：把「按冲击成本扣减后的**日收益均值**」交给它。

    ⚠ 门禁逐字（设计文档 §二 ②）：**扣后日收益均值 <0 ⇒ 拒绝**。
    ⚠ 方向（§四）：`sigma_eta` 是**上界** ⇒ 成本被高估 ⇒ 这里的拒绝读作
      **「可能没问题，但证不出来」**（`RejectKind.NOT_PROVABLY_ADMISSIBLE`），
      ⛔ **不是**「因子不成立」。
    """
    if verdict.criteria[Criterion.IMPACT] is not Status.UNJUDGED:
        raise ValueError(
            f"{verdict.symbol}: ② 已经判过了 —— ⛔ 不许二次注入（会重复记账）；"
            "⚠ 若它是因为量级不可能而 FAILED，正解是修【输入】，⛔ 不是拿一个数把它盖过去")
    if mean_net_return < 0:
        verdict.criteria[Criterion.IMPACT] = Status.FAILED
        verdict.rejects.append(Reject(
            Criterion.IMPACT, RejectKind.NOT_PROVABLY_ADMISSIBLE,
            f"② 扣后日收益均值 <0（实得 {mean_net_return:.6f}）—— ⚠ 依据是**上界**"
            " ⇒ 只说明「证不出它可执行」，⛔ 不构成「因子不成立」的证据"))
    else:
        verdict.criteria[Criterion.IMPACT] = Status.PASSED
    verdict.unjudged.pop(Criterion.IMPACT, None)
    verdict.detail["mean_net_return"] = mean_net_return
    return verdict


def d5_pass_from_sharpe(net_sharpe_after_fill: float, verdict: D5Verdict) -> D5Verdict:
    """③ 的**唯一**判定入口：把「已按可成交量折算后的边际夏普」交给它。

    ⚠ 为什么拆成独立函数：**边际夏普不是单票属性** ⇒ 不能在 `d5_gate` 里用一个
      标称量假装算出来。⇒ **要算它必须先有组合层，而组合层不在这里。**
    """
    if verdict.criteria[Criterion.NET_SHARPE] is not Status.UNJUDGED:
        raise ValueError(
            f"{verdict.symbol}: ③ 已经判过了 —— ⛔ 不许二次注入（会重复记账）")
    if net_sharpe_after_fill <= 0:
        verdict.criteria[Criterion.NET_SHARPE] = Status.FAILED
        verdict.rejects.append(Reject(
            Criterion.NET_SHARPE, RejectKind.NEGATIVE_AFTER_COST,
            f"③ 折算后边际夏普 ≤0（实得 {net_sharpe_after_fill:.4f}）"
            " —— ⚠ 这是【折算后】的，不是纸面值"))
    else:
        verdict.criteria[Criterion.NET_SHARPE] = Status.PASSED
    verdict.unjudged.pop(Criterion.NET_SHARPE, None)
    verdict.detail["net_sharpe_after_fill"] = net_sharpe_after_fill
    return verdict


def is_scale_protection_triggered(x: D5Input) -> bool:
    """⚠ ① 的**定位判据**（设计文档 §5.4）：它触发 = **资金量级已变化**，不是"今天很危险"。

    ⚠ 实测：本项目参与率 ≈ **0.0128%**（1 万元/票 vs 中位股 7,831 万成交额），
      比 `p_max=10%` 低约 **400 倍** ⇒ **正常情况下它永不触发**。
    ⇒ 它**触发**这件事本身就是信号，值钱的不是"拒绝了谁"，是"**资金量级变了**"。

    ⚠ 本函数**只是 `locate_participation` 的一个薄壳** —— 谓词**只有一处定义**，
      ⛔ 这里不许再写一遍（写了就有两份会漂的副本）。
    """
    return locate_participation(x.price * x.planned_qty,
                                x.price * x.v_tradable, x.p_max).constrains
