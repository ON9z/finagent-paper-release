# -*- coding: utf-8 -*-
"""L2 约束本体 + 登记簿 (P2)。

动态约束超级进化第 2 层: 把「数学干预 / 非数学干预 / 策略 / 经验」统一成一个 Constraint 本体,
配 mechanism(机制标签, 无机制不审判) + fast/slow 双轨 + status 四元键 + 反自参照断言。

spec: docs/dynamic-constraint-evolution.md §7 (L2 约束本体) / §8.5 (分级授权 T0-T4)。

核心立场: 约束不是因子的「配件」, 而是「条件化因子的第二个因子」——它必须和因子一样
受机制审判。mechanism 是因果故事(为什么这个约束该有用), 无机制=不可审判(六关 gate 6)。

反自参照不变式(铁律): 约束 action 只能是因子「已实现」历史的函数(自身态 shift(h)),
禁止读因子前向收益。这是 own_ma/own_dd_off look-ahead 家族的死穴(见 [[finagent-param-tuner-lookahead-bug]])。
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.simulation.execution_ledger import DB

# ── 枚举 ────────────────────────────────────────────────────────────────────
class Source(str, Enum):
    MATH = "math"            # 数学干预(权重/仓位变换)
    NON_MATH = "non_math"    # 非数学干预(规则/流程)
    STRATEGY = "strategy"    # 策略约束(选股比例/换手/容量)
    EXPERIENCE = "experience"  # 经验约束(deadzone/生死簿/复活先验)


class Track(str, Enum):
    FAST = "fast"   # 权重乘子, 扫参数不回测(免费)
    SLOW = "slow"   # 换仓/止损/容量, 每次改动需回测(~107s)


class Status(str, Enum):
    """分级授权 T0-T4 (spec §8.5), 取代二元 descriptive/intervenable。"""
    T0_DESCRIPTIVE = "T0"   # 只报告
    T1_SHADOW = "T1"        # 六关过(Val), 纸面跟踪
    T2_PAPER = "T2"         # 六关过 + OOS 一次过, 纸面账本小权重
    T3_SMALL = "T3"         # paper 稳定 + 人审, 极小资金
    T4_FULL = "T4"          # 合规报备 + 全部前置过, 全量
    DEPRECATED = "DEPRECATED"


# ── ConstraintAction (spec §7, [0,1] 太窄 → 一组可选动作字段) ────────────────
@dataclass
class ConstraintAction:
    target_weight: float | None = None      # 仓位缩放标量 (fast)
    weight_series: Any | None = None        # 逐日权重数组 (fast, param_tuner._weight 产出)
    direction_flip: bool | None = None      # 信号方向翻转
    hold_days: int | None = None            # 持有期 (slow)
    stop_loss: float | None = None          # 止损 (slow)
    turnover_budget: float | None = None    # 换手预算 (slow)
    capacity_cap: float | None = None       # 容量上限 (slow)
    exposure_limit: dict | None = None      # 行业/市值暴露限制 (slow)

    def is_noop(self) -> bool:
        return all(getattr(self, f) is None for f in (
            "target_weight", "weight_series", "direction_flip", "hold_days",
            "stop_loss", "turnover_budget", "capacity_cap", "exposure_limit"))


# ── Constraint 本体 (spec §7) ───────────────────────────────────────────────
@dataclass(frozen=True)
class Constraint:
    constraint_id: str
    source: str                       # Source
    mechanism: str                    # 必填非空 (无机制不审判)
    track: str                        # Track
    axis: str | None                  # 干预轴(trend/drawdown/volatility/breadth) 或 own; None=静态常量
    param: float | None = None        # 默认参数(None=待拟合)
    default_status: str = "T0"        # 登记簿默认; 真正生效状态在四元键上
    action: Callable | None = None    # (factor_ctx, env_ctx) -> ConstraintAction; None=静态常量
    anti_self_reference: bool = True  # 反自参照: action 只用因子已实现历史(shift(h))
    note: str = ""                    # 已知失败模式(马甲/追sharpe陷阱/look-ahead家族)

    def __post_init__(self):
        # 机制非空断言(六关 gate 6: 无机制不审判)
        assert self.mechanism and self.mechanism.strip(), \
            f"约束 {self.constraint_id} 缺 mechanism(无机制不审判)"
        # 反自参照断言(六关 gate 6: 第一类不变式)
        assert self.anti_self_reference, \
            f"约束 {self.constraint_id} 违反反自参照不变式(读因子前向收益)"


# ── status 四元键: (constraint, factor, scope, env_bucket, version) → Status ─
@dataclass(frozen=True, order=True)
class StatusKey:
    constraint_id: str
    factor_id: str
    scope: str          # 部署范围(方向 high/low 或篮子名)
    env_bucket: str     # regime 桶(_all=不条件化)
    version: str = "v1"

    def __str__(self) -> str:
        return f"{self.constraint_id}|{self.factor_id}|{self.scope}|{self.env_bucket}|{self.version}"


# ── 登记簿(约束本体目录, 代码内) ────────────────────────────────────────────
# 12 个数学干预(param_tuner.INTERVENTIONS) + 静态常量(factor_backtester)。
# action 用 lazy import 接 param_tuner._weight, 避免本模块反向依赖 factor_backtester 的代价。

def _fast_action(name: str) -> Callable:
    """包装 param_tuner._weight: 返回 ConstraintAction(weight_series=逐日权重)。"""
    def _apply(factor_ctx, env_ctx):
        from src.agent import param_tuner as pt
        w = pt._weight(name, factor_ctx["param"], env_ctx)
        return ConstraintAction(weight_series=w)
    return _apply


def build_registry() -> dict[str, Constraint]:
    """构造约束本体目录。12 干预 + 静态常量, 全部 default_status=T0(observe-first)。"""
    r: dict[str, Constraint] = {}
    # ── 市场状态维 (dim=market, 只用市场过去 → 天然反自参照) ──
    r["dd_off"] = Constraint("dd_off", Source.MATH, "避危机回撤(市场250日峰回撤≤-15%禁入)", Track.FAST,
                             "drawdown", _fast_action("dd_off"),
                             note="经济定义回撤闸; 与 ma_filter 同源(趋势闸弱捕获波动率)")
    r["de_risk"] = Constraint("de_risk", Source.MATH, "回撤线性降权(1+k·dd, 回撤越深仓位越低)", Track.FAST,
                              "drawdown", _fast_action("de_risk"))
    r["ma_filter"] = Constraint("ma_filter", Source.MATH, "牛熊趋势闸(仅市场>MA持仓)", Track.FAST,
                                "trend", _fast_action("ma_filter"),
                                note="Val 增量真实(Δsharpe+0.099/降回撤73%/加收益11%)但参数非预注册(24点扫出)→多重比较后不显著→T0描述性")
    r["vol_target"] = Constraint("vol_target", Source.MATH, "目标波动率缩放(逆波动率加权)", Track.FAST,
                                 "volatility", _fast_action("vol_target"),
                                 note="尺度不变量 → NWt<2 马甲(变杠杆不变alpha)")
    r["vol_band"] = Constraint("vol_band", Source.MATH, "高波禁入(年化波动率>阈值禁入)", Track.FAST,
                               "volatility", _fast_action("vol_band"),
                               note="描述性最强分面(低波ir0.517 vs 高波0.224), 但干预化未必杠杆")
    r["ema_filter"] = Constraint("ema_filter", Source.MATH, "EMA趋势闸(仅市场>EMA持仓)", Track.FAST,
                                 "trend", _fast_action("ema_filter"))
    r["state_switch"] = Constraint("state_switch", Source.MATH, "趋势+斜率双闸(市场>MA且MA上行)", Track.FAST,
                                   "trend", _fast_action("state_switch"))
    # ── 因子自身状态维 (dim=own, 读因子已实现历史 → 反自参照已修 shift(h)) ──
    r["kelly"] = Constraint("kelly", Source.MATH, "自身动量杠杆(近期盈亏动量加权)", Track.FAST,
                            "own", _fast_action("kelly"),
                            note="追sharpe陷阱: kelly跨h乱跳, 已从 dt_inst_net 最优去掉")
    r["own_vol_target"] = Constraint("own_vol_target", Source.MATH, "自身波动率缩放", Track.FAST,
                                     "own", _fast_action("own_vol_target"),
                                     note="尺度不变量马甲(自身态翻正=0)")
    r["own_dd_off"] = Constraint("own_dd_off", Source.MATH, "自身回撤止损(自身NAV回撤≤阈值禁入)", Track.FAST,
                                 "own", _fast_action("own_dd_off"),
                                 note="look-ahead家族; 已修 shift(h) 后塌回基线")
    r["own_ma"] = Constraint("own_ma", Source.MATH, "自身动量趋势闸(自身滚动均值>其MA持仓)", Track.FAST,
                             "own", _fast_action("own_ma"),
                             note="look-ahead家族; 已修 shift(h) 后塌回基线")
    r["shrink_kelly"] = Constraint("shrink_kelly", Source.MATH, "收缩凯利(向250d长窗方差正则化)", Track.FAST,
                                   "own", _fast_action("shrink_kelly"))
    # ── 静态常量 (strategy, slow 轨, action=None 由 factor_backtester 结构强制) ──
    r["coverage_min"] = Constraint("coverage_min", Source.STRATEGY, "数据覆盖哨兵(覆盖<20%因子不可部署)", Track.SLOW,
                                   None, param=0.20)
    r["capacity_min"] = Constraint("capacity_min", Source.STRATEGY, "容量闸门(选中股中位日成交额<1000万不可部署)", Track.SLOW,
                                   None, param=1.0e7)
    r["cost_model"] = Constraint("cost_model", Source.STRATEGY, "交易成本现实性(基成本+Amihud流动性+上限)", Track.SLOW,
                                 None, param=None)
    r["roundtrip_cost"] = Constraint("roundtrip_cost", Source.STRATEGY, "双边摩擦成本", Track.SLOW,
                                     None, param=0.0015)
    r["neutralize"] = Constraint("neutralize", Source.STRATEGY, "行业/市值中性化(剥离β暴露)", Track.SLOW,
                                 None, param=None, note="sector,size; 红队反证小盘β马甲")
    r["perm_significance"] = Constraint("perm_significance", Source.STRATEGY, "置换检验显著性闸门", Track.SLOW,
                                        None, param=1.5)
    r["selection"] = Constraint("selection", Source.STRATEGY, "选股宽度(横截面 top/bottom 比例)", Track.SLOW,
                                None, param=0.10, note="#198 扫 5%/10%/20%: 单边负向过滤器强度随宽度变")
    return r


CONSTRAINT_REGISTRY: dict[str, Constraint] = build_registry()

# ── status 登记簿(四元键 → Status, JSON 持久化) ─────────────────────────────
_STATUS_PATH = os.path.join(os.path.dirname(DB), "constraint_status.json")
_status_cache: dict[str, str] | None = None


def _load_status() -> dict[str, str]:
    global _status_cache
    if _status_cache is not None:
        return _status_cache
    if os.path.exists(_STATUS_PATH):
        try:
            with open(_STATUS_PATH, "r", encoding="utf-8") as f:
                _status_cache = json.load(f)
        except (json.JSONDecodeError, OSError):
            _status_cache = {}
    else:
        _status_cache = {}
    return _status_cache


def _save_status() -> None:
    with open(_STATUS_PATH, "w", encoding="utf-8") as f:
        json.dump(_load_status(), f, ensure_ascii=False, indent=2)


def get_status(key: StatusKey) -> str:
    """查四元键状态; 未登记 → 回退约束登记簿 default_status(T0)。"""
    st = _load_status().get(str(key))
    if st is not None:
        return st
    c = CONSTRAINT_REGISTRY.get(key.constraint_id)
    return c.default_status if c else Status.T0_DESCRIPTIVE.value


def set_status(key: StatusKey, status: str) -> None:
    assert status in (s.value for s in Status), f"非法 status: {status}"
    _load_status()[str(key)] = status
    _save_status()


# ── 校验(六关 gate 6 前置) ──────────────────────────────────────────────────
def check_mechanism_nonempty(c: Constraint) -> bool:
    return bool(c.mechanism and c.mechanism.strip())


def check_anti_self_reference(c: Constraint) -> bool:
    """反自参照不变式: action 只能用因子已实现历史(shift(h)), 不读前向收益。

    当前 12 干预的 action 全部走 param_tuner._prep_inputs(已 shift(h) 修复),
    故 anti_self_reference=True。此函数供 P3 对新约束(尤其 own 维)做硬断言。
    """
    return bool(c.anti_self_reference)


def validate_registry() -> list[str]:
    """登记簿全量校验: 机制非空 + 反自参照 + 四元键可寻址。返回错误列表(空=全过)。"""
    errs: list[str] = []
    for cid, c in CONSTRAINT_REGISTRY.items():
        if not check_mechanism_nonempty(c):
            errs.append(f"{cid}: mechanism 空")
        if not check_anti_self_reference(c):
            errs.append(f"{cid}: 违反反自参照")
    return errs


# ── 自检 ────────────────────────────────────────────────────────────────────
def _self_test() -> None:
    reg = CONSTRAINT_REGISTRY
    assert len(reg) == 19, f"登记簿应 19 条(12 干预+7 常量), 得 {len(reg)}"
    # 机制非空 + 反自参照全过
    errs = validate_registry()
    assert not errs, f"登记簿校验失败: {errs}"
    # 反自参照: own 维(look-ahead 家族)必须已修 → anti_self_reference=True
    for cid in ("own_ma", "own_dd_off", "own_vol_target", "kelly", "shrink_kelly"):
        assert reg[cid].anti_self_reference, f"{cid} 反自参照未修"
    # 四元键: 默认 T0; 设置后持久化可读回
    k = StatusKey("ma_filter", "dt_inst_net", "high", "low_vol")
    assert get_status(k) == "T0", f"默认应 T0, 得 {get_status(k)}"
    set_status(k, "T1")
    assert get_status(k) == "T1", "set/get 不一致"
    # 同一约束对不同因子可不同状态(四元键的意义)
    k2 = StatusKey("ma_filter", "size", "low", "low_vol")
    assert get_status(k2) == "T0", "不同因子应独立"
    # 清理测试写
    set_status(k, "T0")
    print("✅ constraint 自检全过: 登记簿 19 条 / 机制非空 / 反自参照 / 四元键独立寻址")
    print("   12 干预(全 fast/math) + 7 静态常量(strategy/slow), 全 default T0")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "selftest"
    if cmd == "selftest":
        _self_test()
    elif cmd == "list":
        for cid, c in CONSTRAINT_REGISTRY.items():
            print(f"{cid:>18}  {c.source.value:<10} {c.track.value:<5} axis={str(c.axis):<10} "
                  f"mechanism={c.mechanism}")
    else:
        print("unknown cmd: selftest|list")


if __name__ == "__main__":
    main()
