"""风险预算决策层 — 配置引擎的「活决策」(总纲 ①, 09-06 定框架)。

把 allocation_backtester 里写死的 DIV_WEIGHT=0.80 / BOND_WEIGHT=0.20 升级为
「波动率目标驱动的动态权重」。框架参数已由用户拍板:
  波动率目标 = 7%   权益权重方法 = 逆波动率   再平衡 = 季度主 + 月度硬触发

诚实边界(regime 铁律, 见 [[finagent-regime-dependence-verdict]]):
  「逆波动率」若做跨资产风险平价(权益 vs 国债), 国债 2% 波动会把权益挤到 ~12%、
  组合波动仅 ~2.2%、年化 ~3%(P5b「80% 国债→4.54%」的数学本质)。这与「7% 目标
  → 6-8% 收益」互斥: 7% 只能靠把波动预算集中在权益(红利价值牛 = regime 顺风)。
  所以「逆波动率」落实为【权益波动率目标】w_eq = target_vol / eq_realized_vol,
  国债作为唯一已证分散器拿固定 20%, 现金残余。这是唯一既不造假、又能到 6-8% 的形态。

纯函数, 可单测; 无 IO / 无 numpy。
"""
from __future__ import annotations

TARGET_VOL = 0.07          # 总组合目标波动率(用户拍板: 折中 7%)
MAX_EQUITY = 0.60          # 权益权重封顶(防权益波动率过低时过度集中)
BOND_STRUCTURAL = 0.20     # 国债固定结构分散器(唯一已证负相关)
DRIFT_TOL = 0.05           # 月度硬触发: 实际 vs 目标权重漂移 > 5pp 则再平衡
DD_THRESHOLD = 0.10        # 峰值回撤阈值(何时收手; 09-06 由 15% 收紧到 10%, 让「何时收手」真正可触发)
DD_EQUITY_SCALE = 0.5      # 回撤 > 阈值 → 权益权重减半, 差额转现金


def equity_weight(equity_vol: float, *, target_vol: float = TARGET_VOL,
                  cap: float = MAX_EQUITY) -> float:
    """逆波动率: 权益目标权重 = 目标波动率 / 权益已实现波动率, 封顶。

    权益波动率越高, 目标权重越低(自动降杠杆); 越平静, 权重越高。
    """
    if equity_vol is None or equity_vol <= 0 or equity_vol != equity_vol:  # 含 NaN
        return 0.0
    return min(target_vol / equity_vol, cap)


def apply_drawdown_de_risk(w_eq: float, drawdown: float | None, *,
                           threshold: float = DD_THRESHOLD,
                           scale: float = DD_EQUITY_SCALE) -> float:
    """何时收手: 峰值回撤超阈值 → 权益权重减半(转现金), 回撤修复后恢复。"""
    if drawdown is not None and drawdown > threshold:
        return w_eq * scale
    return w_eq


def target_weights(equity_vol: float, drawdown: float | None = None, *,
                   target_vol: float = TARGET_VOL, bond: float = BOND_STRUCTURAL) -> dict:
    """计算 (equity, bond, cash) 目标权重, 三者之和恒为 1。

    权益 = 逆波动率(封顶) 再经回撤降仓; 国债 = 固定结构分散器(不超过剩余);
    现金 = 残余。
    """
    w_eq = equity_weight(equity_vol, target_vol=target_vol)
    w_eq = apply_drawdown_de_risk(w_eq, drawdown)
    w_eq = max(0.0, min(w_eq, 1.0))
    w_bond = min(bond, 1.0 - w_eq)
    w_cash = max(0.0, 1.0 - w_eq - w_bond)
    return {"equity": w_eq, "bond": w_bond, "cash": w_cash}


def should_rebalance(actual: float, target: float, tol: float = DRIFT_TOL) -> bool:
    """月度硬触发: 实际权重偏离目标超阈值则再平衡。"""
    return abs(actual - target) > tol
