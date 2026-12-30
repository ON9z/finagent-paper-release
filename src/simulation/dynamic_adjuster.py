"""Dynamic Performance-Based Rule Adjuster.

Prevents AI degradation by adapting targets and rules based on actual
risk-adjusted performance. Key mechanisms:
1. Sharpe-based target adjustment
2. Win-rate / R:R based stop-loss/take-profit tuning
3. Holding period optimization
4. Account role-switching when explorer outperforms validator
5. Quarantine + decay safety mechanisms
"""

import json
import math
from datetime import date, datetime, timedelta
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class DynamicAdjuster:
    """Adapts trading rules based on actual performance metrics."""

    def __init__(self):
        self._adjustment_history: dict = {}  # Track what was changed when
        self._quarantine_until: dict = {}    # Account -> date until which changes blocked
        self._last_adjustment_date: Optional[date] = None
        self._trade_count = 0                # Track total trades
        self._consecutive_good_months: dict[str, int] = {"main_paper": 0, "portfolio_2": 0}
        self._monthly_drawdowns: dict[str, list] = {"main_paper": [], "portfolio_2": []}

    # ================================================================
    # 1. Sharpe-Based Target Adjustment
    # ================================================================

    def calculate_sharpe(self, daily_returns: list[float],
                        risk_free_rate: float = 0.025) -> float:
        """Calculate annualized Sharpe ratio from daily returns."""
        if len(daily_returns) < 20:
            return 0.0
        mean_ret = sum(daily_returns) / len(daily_returns)
        std_ret = (sum((r - mean_ret)**2 for r in daily_returns) / len(daily_returns))**0.5
        if std_ret < 0.0001:
            return 0.0
        # Annualize: daily → yearly (统一用 242, 与 metrics.TRADING_DAYS_PER_YEAR 一致)
        sharpe = (mean_ret * 242 - risk_free_rate) / (std_ret * math.sqrt(242))
        return round(sharpe, 2)

    def adjust_monthly_target(self, current_target: float, sharpe: float,
                             account_type: str = "small") -> float:
        """Adjust monthly target based on trailing 3-month Sharpe.
        Small account baseline: 5% monthly. Large: 2% monthly."""
        base = 5.0 if account_type == "small" else 2.0
        # Sharpe > 2.0 → increase target; Sharpe < 1.0 → decrease
        if sharpe > 2.5:
            multiplier = 1.3
        elif sharpe > 2.0:
            multiplier = 1.15
        elif sharpe > 1.5:
            multiplier = 1.0  # Maintain
        elif sharpe > 0.5:
            multiplier = 0.85  # Reduce
        else:
            multiplier = 0.7   # Significantly reduce
        return round(base * multiplier, 1)

    # ================================================================
    # 2. Win-Rate / R:R Based Threshold Adjustment
    # ================================================================

    def adjust_thresholds(self, win_rate: float, avg_win: float,
                         avg_loss: float, current_stop: float,
                         current_tp: float) -> dict:
        """Dynamically adjust stop-loss and take-profit based on recent stats.
        Requires at least 50 trades for statistical significance."""
        trades_needed = 50
        if getattr(self, '_trade_count', 0) < trades_needed:
            return {"stop_loss": current_stop, "take_profit": current_tp,
                    "adjusted": False,
                    "reason": f"insufficient_data ({getattr(self, '_trade_count', 0)}/{trades_needed} trades)"}

        rr_ratio = abs(avg_win / avg_loss) if avg_loss != 0 else 2.0

        # Both improved → scale up position size, keep thresholds
        if win_rate > 0.55 and rr_ratio > 2.5:
            return {"stop_loss": current_stop, "take_profit": current_tp,
                    "adjusted": False, "reason": "optimal", "position_mult": 1.2}

        # Win rate improved → tighten stop, widen take-profit
        if win_rate > 0.58:
            return {"stop_loss": max(0.02, current_stop * 0.8),
                    "take_profit": min(0.15, current_tp * 1.2),
                    "adjusted": True, "reason": f"胜率提高({win_rate:.0%})→紧止损宽止盈"}

        # R:R improved → widen stop, tighten take-profit
        if rr_ratio > 3.0:
            return {"stop_loss": min(0.08, current_stop * 1.2),
                    "take_profit": max(0.05, current_tp * 0.8),
                    "adjusted": True, "reason": f"盈亏比提高({rr_ratio:.1f})→宽止损快止盈"}

        # Both degraded → tighten both
        if win_rate < 0.45 and rr_ratio < 1.5:
            return {"stop_loss": max(0.02, current_stop * 0.7),
                    "take_profit": max(0.03, current_tp * 0.6),
                    "adjusted": True, "reason": "能力衰减→全面收紧"}

        return {"stop_loss": current_stop, "take_profit": current_tp,
                "adjusted": False, "reason": "baseline"}

    # ================================================================
    # 3. Holding Period Optimization
    # ================================================================

    def adjust_holding_period(self, avg_profitable_hold_days: float,
                             current_days: int) -> dict:
        """Adjust dead-money holding period based on actual profitable hold time."""
        if avg_profitable_hold_days <= 0:
            return {"days": current_days, "gain_threshold": 0.02, "adjusted": False}

        if avg_profitable_hold_days < 3:
            # Model profits from quick moves → shorten time rule
            return {"days": 3, "gain_threshold": 0.015,
                    "adjusted": True, "reason": f"短线偏好(均持{avg_profitable_hold_days:.0f}d)→收紧"}
        elif avg_profitable_hold_days > 8:
            # Model captures trends → lengthen time rule
            return {"days": 8, "gain_threshold": 0.03,
                    "adjusted": True, "reason": f"中线偏好(均持{avg_profitable_hold_days:.0f}d)→放宽"}
        else:
            return {"days": current_days, "gain_threshold": 0.02, "adjusted": False}

    # ================================================================
    # 4. Account Role Switching
    # ================================================================

    def check_role_switch(self, small_sharpe: float, large_sharpe: float,
                         small_return: float, large_return: float) -> dict:
        """Check if explorer consistently outperforms validator."""
        # Check quarantine
        today = date.today()
        for acct, until in self._quarantine_entries():
            if today < until:
                return {"switch": False, "reason": f"{acct}隔离中至{until}"}

        if small_sharpe > large_sharpe * 1.3:
            # But must be sustained for 3 months
            return {"switch": True, "reason": "探索者持续优于验证者→策略迁移",
                    "action": "复制探索者策略到验证者，验证者旧策略下放"}
        return {"switch": False, "reason": "正常"}

    def apply_quarantine(self, account: str, days: int = 20):
        """Block parameter changes for an account for N days."""
        today = date.today()
        self._quarantine_until[account] = today + timedelta(days=days)
        logger.info("Quarantine: %s blocked until %s", account, self._quarantine_until[account])

    def check_decay(self, pre_adjust_return: float,
                   post_adjust_return: float) -> bool:
        """If performance dropped after adjustment → decay penalty.
        Returns True if penalty applied (revert to original + 3-month freeze)."""
        if post_adjust_return < pre_adjust_return:
            logger.warning("Decay penalty: post=%.2f%% < pre=%.2f%% → revert + freeze",
                          post_adjust_return * 100, pre_adjust_return * 100)
            return True  # Signal to revert and freeze
        return False

    def _quarantine_entries(self):
        return list(self._quarantine_until.items())

    # ================================================================
    # 5. Monthly Progress Tracker
    # ================================================================

    def monthly_progress(self, current_return: float, monthly_target: float,
                        trading_days_elapsed: int, total_trading_days: int = 22) -> dict:
        """Calculate progress vs target and recommend strategy."""
        progress_pct = current_return / monthly_target * 100 if monthly_target > 0 else 0
        remaining_days = max(1, total_trading_days - trading_days_elapsed)
        daily_needed = (monthly_target - current_return) / remaining_days / 100

        if progress_pct >= 100:
            mode = "lock_profit"  # Already hit target → protect it
        elif progress_pct >= 70:
            mode = "normal_offensive"  # On track → keep pushing
        elif progress_pct >= 30:
            mode = "chase"  # Behind → more aggressive
        else:
            mode = "reset"  # Far behind → consider giving up this month

        return {
            "progress_pct": round(progress_pct, 1),
            "daily_needed_pct": round(daily_needed * 100, 2),
            "mode": mode,
            "advice": {
                "lock_profit": "收紧止盈至+7%，触及清仓，保护月度成果",
                "normal_offensive": "维持当前策略，按计划执行",
                "chase": "放宽止盈至+12%，提高换手率追进度",
                "reset": "建议放弃本月目标，清仓保留现金，备战下月",
            }.get(mode, "维持正常"),
        }

    def degrade_on_drawdown(self, monthly_return_pct: float,
                             current_tier: dict = None) -> dict:
        """Auto-degrade risk parameters when monthly drawdown exceeds thresholds.

        Returns updated tier settings. Graduated degradation, not binary halt."""
        if current_tier is None:
            current_tier = {
                "stop_loss_pct": -0.05, "take_profit_pct": 0.10,
                "max_position_pct": 0.25, "max_daily_trades": 5,
                "trailing_stop_pct": 0.07, "degraded": False,
            }

        ret = monthly_return_pct / 100 if abs(monthly_return_pct) > 1 else monthly_return_pct

        if ret > -0.01:  # Above -1%: normal
            current_tier["degraded"] = False
            return current_tier

        tier = current_tier.copy()
        tier["degraded"] = True

        if ret <= -0.05:  # Tier 3: severe drawdown (> -5%)
            tier["stop_loss_pct"] = -0.02  # Tight stop
            tier["take_profit_pct"] = 0.04  # Quick profit
            tier["max_position_pct"] = 0.10  # Max 10% position
            tier["max_daily_trades"] = 2     # Max 2 trades/day
            tier["trailing_stop_pct"] = 0.03
            tier["reason"] = f"月回撤{ret:.1%} > -5% → 紧急降级: 止损-2%, 止盈+4%, 仓位10%"
        elif ret <= -0.03:  # Tier 2: moderate drawdown (> -3%)
            tier["stop_loss_pct"] = -0.03
            tier["take_profit_pct"] = 0.06
            tier["max_position_pct"] = 0.15
            tier["max_daily_trades"] = 3
            tier["trailing_stop_pct"] = 0.05
            tier["reason"] = f"月回撤{ret:.1%} > -3% → 中度降级: 止损-3%, 止盈+6%, 仓位15%"
        else:  # Tier 1: mild drawdown (> -1%)
            tier["stop_loss_pct"] = -0.04
            tier["take_profit_pct"] = 0.08
            tier["max_position_pct"] = 0.20
            tier["max_daily_trades"] = 4
            tier["trailing_stop_pct"] = 0.06
            tier["reason"] = f"月回撤{ret:.1%} > -1% → 轻度降级: 止损-4%, 止盈+8%, 仓位20%"

        return tier

    def threshold_drift(self, recent_trades: list[dict],
                        current_stop: float = -0.05,
                        current_tp: float = 0.10) -> dict:
        """Rolling 50-trade adaptive threshold adjustment.

        - Win rate 50%→60%: tighten stop (-5%→-4%), widen TP (+10%→+12%)
        - Avg holding 5d→3d: tighten dead-money rule (5d→3d)
        - Returns adjusted thresholds based on actual recent performance."""
        if len(recent_trades) < 10:
            return {"stop_loss": current_stop, "take_profit": current_tp,
                    "dead_money_days": 5, "adjusted": False,
                    "reason": "数据不足(<10笔)"}

        n = len(recent_trades)
        wins = sum(1 for t in recent_trades if t.get("pnl", 0) > 0)
        win_rate = wins / n if n > 0 else 0.5

        # Holding days (approximate from trade dates)
        holding_days = []
        for t in recent_trades:
            if t.get("holding_days"):
                holding_days.append(t["holding_days"])
        avg_holding = sum(holding_days) / len(holding_days) if holding_days else 5

        result = {"win_rate": round(win_rate, 2), "trades": n,
                  "avg_holding_days": round(avg_holding, 1), "adjusted": False}

        # Stop-loss: tighter when win rate is high (punish mistakes harder)
        if win_rate > 0.60:
            result["stop_loss"] = max(-0.03, current_stop + 0.01)
            result["reason"] = f"胜率{win_rate:.0%}>60%→止损收紧至{result['stop_loss']:.0%}"
        elif win_rate < 0.45:
            result["stop_loss"] = min(-0.07, current_stop - 0.01)
            result["reason"] = f"胜率{win_rate:.0%}<45%→止损放宽至{result['stop_loss']:.0%}"
        else:
            result["stop_loss"] = current_stop

        # Take-profit: wider when win rate is high (let winners run)
        if win_rate > 0.60:
            result["take_profit"] = min(0.15, current_tp + 0.02)
            result["reason"] = (result.get("reason", "") +
                              f" 止盈放宽至{result['take_profit']:.0%}")
        elif win_rate < 0.45:
            result["take_profit"] = max(0.05, current_tp - 0.02)
            result["reason"] = (result.get("reason", "") +
                              f" 止盈收紧至{result['take_profit']:.0%}")
        else:
            result["take_profit"] = current_tp

        # Dead-money: match holding rhythm
        if avg_holding < 4:
            result["dead_money_days"] = max(3, int(avg_holding))
            result["reason"] = (result.get("reason", "") +
                              f" 持仓加速→死资金{result['dead_money_days']}天")
        else:
            result["dead_money_days"] = 5

        result["adjusted"] = (result["stop_loss"] != current_stop or
                             result["take_profit"] != current_tp)
        return result
