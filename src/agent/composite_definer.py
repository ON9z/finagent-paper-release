"""组合定义器 — v3 框架第0步: 定义组合(对象+目标+基准), 使「净边际贡献」有定义域。

背景(v3 铁律, 见 docs/factor-composite-framework.md §0/§2):
  没有「对象+目标+基准」, 「边际贡献」就没有定义域, 会退回「先贴标签再谈组合」(v2 的错)。
本模块钉死组合(CompositeSpec) + 给两个测量:
  1. measure(): 单个代理在组合口径下的净边际贡献(长多短空组合的净超额 + 净t)。
  2. drop_one_marginal(): 组合里每个分量的「去掉它」边际贡献(区分「低相关→高边际」)。

口径与 factor_backtester 完全一致: 收盘后信号(t)→次日开盘入场(t+1)→持有 h 日收盘出场。
目标默认 = net_excess(test.excess_net_per_horizon, 已扣动态摩擦成本), 附带 net_t 显著性。
基准 = 全市场等权(benchmark; 长多短空本身市场中性, 超额基准=0)。

⚠️ 目标值解释: net_excess 是「每持有期」净超额(如 20 日 +0.64%), 非年化。族诊断固定 horizon,
  故同族代理间可比; 跨 horizon 不可比(勿拿 h=5 的 net_excess 比 h=20)。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.agent import factor_library as fl
from src.agent.factor_backtester import (FactorBacktester, DEFAULT_NEUTRALIZE,
                                        CAPACITY_MIN_AMOUNT, COST_CAP)

# 目标指标名 → (res 内点路径, 中文说明)
OBJECTIVES: dict[str, tuple[str, str]] = {
    "net_excess":   ("test.excess_net_per_horizon", "净超额/持有期(扣动态成本)"),
    "net_t":        ("test.excess_net_t",           "净超额 NW t(显著性)"),
    "gross_excess": ("test.excess_per_horizon",     "毛超额/持有期"),
    "ic_ir":        ("test.ic_ir",                  "IC 信息比"),
}

# ── §5④ 成本/容量附条件 ────────────────────────────────────────────────────────
# 框架 §5 标题逐字:「需要的新基建(**没有这些, 上面全是空话**)」。④ 逐字
# (docs/factor-composite-framework.md §5.4): 「每个代理级结论都带『在什么换手/容量预算下成立』」。
#
# ⚠ 本模块【只报条件的实测值 + 其前提的状态】, ⛔ 恒不产出「可部署」结论 —— 因为三处前提
#   当前【均不可用】, 而附条件的意义【正在于】让结论不能在这些前提失效时被当成可部署:
#   · 容量阈值 CAPACITY_MIN_AMOUNT: docs/falsified-registry.md C13 判其「假设本身错」——
#     把【账户总资金】当【单票金额】(实际分散几十只、每只 2~5 万, 占 1000 万成交额仅 0.25%),
#     已直接导致 amihud 被误杀 ⇒ 该常量【已需重估】。
#   · 成本层: 同册 C14 —— 「成本口径 B/C 仍未重跑(#362 未落地), 成本层当前不可用」。
#   · 换手: 回测为【日频滚动】口径(每日重选、持有 h 日; 实测 h=20 时 n_eff/n 低至 6.5%,
#     见 factor_backtester._n_eff), ⛔ 不是「每 h 日一次满换手」⇒ 换手未受独立约束。
CAPACITY_THRESHOLD_STATUS = "已证伪待重估(falsified-registry C13)"
COST_LAYER_STATUS = "当前不可用(falsified-registry C14: B/C 口径未重跑 #362)"
TURNOVER_REGIME = "日频滚动(每日重选+持有 h 日) ⇒ 换手未受独立约束"

# §5④ 的【单点开关】: 三处前提全可用才置 True。
# ⚠ 它【是】一个常量, 但刻意做成【具名 + 单点】—— 而不是把 `False` 散在返回字典里。
#   理由: ① 未来重估完容量阈值、成本层恢复后, 只需翻这一处;
#         ② 它可被测试 monkeypatch ⇒ 下游链路(deployable → cost_verified → 维度结论)
#            才是【可证伪的】, 而非恒真的字面量(见 tests/test_composite_conditions.py)。
_PREMISES_OK = False


def conditions_of(res: dict) -> dict:
    """从 FactorBacktester.backtest*() 的结果里提取 §5④ 的成本/容量附条件。

    ⛔ 只给【实测值 + 前提状态】; `deployable` 恒 False(理由见模块头三处前提),
       ⇒ 调用方【不能】拿本 dict 做可部署性判断, 只能拿它做「前提失效」的披露。
    """
    full = res.get("full") or {}
    cap = full.get("capacity_med_amount")
    try:
        cap = None if cap is None else float(cap)
    except (TypeError, ValueError):
        cap = None
    return {
        # —— 容量: 实测值 + 当前(已证伪)阈值 + 该阈值的状态 ——
        "capacity_med_amount": cap,
        "capacity_threshold": CAPACITY_MIN_AMOUNT,
        "capacity_threshold_status": CAPACITY_THRESHOLD_STATUS,
        # ⚠ 只报「在【当前(已证伪)】阈值下过不过」, 供人看量级; ⛔ 不是有效判据。
        "capacity_pass_at_falsified_threshold": (
            None if cap is None else bool(cap >= CAPACITY_MIN_AMOUNT)),
        # —— 成本: 模型参数(实测) + 该层的状态 ——
        "cost_model": full.get("cost_model"),
        "cost_cap": COST_CAP,
        "cost_layer_status": COST_LAYER_STATUS,
        # —— 换手: 口径声明 ——
        "turnover_regime": TURNOVER_REGIME,
        # —— 结论级: 由单点开关派生(⛔ 不是散落的字面量) ——
        "deployable": _PREMISES_OK,
        "deployable_reason": ("" if _PREMISES_OK else
                              "§5④ 前提当前均不可用: 容量阈值" + CAPACITY_THRESHOLD_STATUS
                              + " / 成本层" + COST_LAYER_STATUS),
    }


def conditions_line(cond: dict | None) -> str:
    """单行渲染附条件 —— 供报告面消费, 使条件【真的出现在被读的输出里】(非只挂在 dict 上)。"""
    if not cond:
        return "⚠ 成本/容量附条件: **未测得**(该代理无 res / 无 full 段)"
    cap = cond.get("capacity_med_amount")
    cap_s = "未测得" if cap is None else f"{cap / 1e4:,.0f} 万元"
    thr = cond.get("capacity_threshold")
    thr_s = "n/a" if thr is None else f"{thr:.0e}"
    dep = cond.get("deployable")
    # ⚠ 不再把 deployable_reason 接到行尾 —— 它的内容(C13/C14)本行前半已经印过,
    #   接上去会让同一行重复两遍(实测踩到)。dict 里仍保留该字段供程序化消费。
    return (f"⚠ 成本/容量附条件: 容量实测 = {cap_s}; "
            f"阈值 {thr_s} {cond.get('capacity_threshold_status', '状态未知')}; "
            f"成本层 {cond.get('cost_layer_status', '状态未知')}; "
            f"换手口径 {cond.get('turnover_regime', '未声明')} "
            f"⇒ **deployable={dep}**")


@dataclass(frozen=True)
class CompositeSpec:
    """组合定义(对象+目标+基准)。frozen=定义后不可改(预注册语义, 见 v3 §5.3)。

    对象 = 长多短空 top/bottom selection 组合; 目标 = objective 指标;
    基准 = 全市场等权(benchmark, 长多短空市场中性所以超额基准=0)。
    """
    selection: float = 0.10                 # 长多短空 top/bottom 10%
    horizon: int = 20                       # 持有期(交易日)
    neutralize: str | None = DEFAULT_NEUTRALIZE  # 'sector,size' 中性化 / None 关闭
    entry_lag: int = 1                      # T+1 入场(现实)
    cost_scale: float = 1.0                 # 成本缩放(#260 敏感性)
    objective: str = "net_excess"           # 目标指标, 见 OBJECTIVES
    benchmark: str = "market_ew"            # 基准: 全市场等权


def objective_value(res: dict, objective: str = "net_excess") -> float | None:
    """从 FactorBacktester.backtest*() 返回 dict 里提取目标标量(路径见 OBJECTIVES)。"""
    path = OBJECTIVES[objective][0]
    node: Any = res
    for key in path.split("."):
        node = (node or {}).get(key)
        if node is None:
            return None
    try:
        return float(node)
    except (TypeError, ValueError):
        return None


class CompositeDefiner:
    """在 CompositeSpec 钉死的组合口径下测「净边际贡献」。

    持一个 FactorBacktester(其内部 _data() 有缓存), 复用同一数据加载, 避免族诊断反复读库。
    """

    def __init__(self, bt: FactorBacktester | None = None,
                 spec: CompositeSpec | None = None):
        self.bt = bt or FactorBacktester()
        self.spec = spec or CompositeSpec()

    def _bt_kwargs(self) -> dict:
        return {
            "selection": self.spec.selection,
            "horizon": self.spec.horizon,
            "neutralize": self.spec.neutralize,
            "entry_lag": self.spec.entry_lag,
            "cost_scale": self.spec.cost_scale,
        }

    def _composite_kwargs(self) -> dict:
        """backtest_composite 只接受 selection/horizon/neutralize(无 entry_lag/cost_scale,
        内部硬编码 entry_lag=1/cost_scale=1.0)。组合路径与 spec 的 entry_lag/cost_scale 解耦。"""
        return {
            "selection": self.spec.selection,
            "horizon": self.spec.horizon,
            "neutralize": self.spec.neutralize,
        }

    def measure(self, factor: str, params: dict | None = None,
                direction: str | None = None) -> dict:
        """单个代理在组合口径下的净边际贡献。

        返回 {factor, params, direction, objective, objective_name, net_excess, net_t,
              gross_excess, coverage, verdict, conditions, res}。
        """
        direction = direction or fl.FACTOR_DIRECTION.get(factor, "high")
        res = self.bt.backtest(factor, params, direction=direction, **self._bt_kwargs())
        return {
            "factor": factor,
            "params": params or {},
            "direction": direction,
            "objective": objective_value(res, self.spec.objective),
            "objective_name": self.spec.objective,
            "net_excess": objective_value(res, "net_excess"),
            "net_t": objective_value(res, "net_t"),
            "gross_excess": objective_value(res, "gross_excess"),
            "coverage": (res.get("full") or {}).get("coverage"),
            "verdict": (res.get("verdict") or {}).get("verdict"),
            # §5④: 每个代理级结论都带「在什么换手/容量预算下成立」—— 含前提状态(见模块头)。
            "conditions": conditions_of(res),
            "res": res,
        }

    def drop_one_marginal(self, components: list[dict], weights: list[int],
                          direction: str = "high") -> dict:
        """组合里每个分量的「去掉它」边际贡献。

        marginal_i = 目标(全组合) - 目标(去掉分量 i)。正值 = 该分量在其余分量之外还有增量
        (低相关→高边际), 负值 = 该分量拖累组合(被其余分量覆盖/冗余)。
        """
        full = self.bt.backtest_composite(components, weights, direction=direction,
                                          **self._composite_kwargs())
        full_obj = objective_value(full, self.spec.objective)
        rows: list[dict] = []
        for i, (comp, w) in enumerate(zip(components, weights)):
            if w == 0:
                continue
            sub_components = components[:i] + components[i + 1:]
            sub_weights = weights[:i] + weights[i + 1:]
            sub = self.bt.backtest_composite(sub_components, sub_weights, direction=direction,
                                             **self._composite_kwargs())
            sub_obj = objective_value(sub, self.spec.objective)
            marginal = None
            if full_obj is not None and sub_obj is not None:
                marginal = round(full_obj - sub_obj, 6)
            rows.append({
                "factor": comp["factor"], "params": comp.get("params", {}), "weight": w,
                "full_objective": full_obj, "drop_objective": sub_obj,
                "marginal": marginal,
            })
        return {"full_objective": full_obj, "objective_name": self.spec.objective,
                "marginals": rows}
