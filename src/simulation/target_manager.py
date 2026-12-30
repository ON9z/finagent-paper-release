"""Dynamic Target Management System — math-driven, capability-linked, dual-account.

Core formula:
  monthly_target = risk_free_rate + (3-month Sharpe × market_volatility)

Three-tier decomposition:
  Annual hard floor → quarterly elastic → monthly calibration

Dual-account differentiation:
  Explorer (5万): +50~80% target, -8% DD tolerated
  Validator (50万): +25~30% target, -3% DD strict cap
"""

import json
from datetime import date, timedelta
from typing import Optional

import numpy as np

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

RISK_FREE_RATE = 0.025  # 2.5% annual → ~0.2% monthly


class TargetManager:
    """Dynamic target calculation with capability-linked auto-adjustment."""

    def __init__(self):
        self._history: dict[str, list] = {"main_paper": [], "portfolio_2": []}
        self._capability_tiers: dict[str, str] = {}  # account -> tier
        self._position_multipliers: dict[str, float] = {"main_paper": 1.0, "portfolio_2": 1.0}

    # ================================================================
    # 1. Dynamic Target Formula
    # ================================================================

    def calculate_monthly_target(self, account: str,
                                  sharpe_3m: float = 0.0,
                                  market_volatility: float = 0.04,
                                  annual_target_pct: float = 30.0) -> dict:
        """Core formula: monthly_target = RF + (Sharpe × market_vol).

        Args:
            account: 'main_paper' or 'portfolio_2'
            sharpe_3m: Rolling 3-month Sharpe ratio
            market_volatility: Expected monthly market volatility (annualized→monthly)
            annual_target_pct: Annual target percentage (for proportional scaling)

        Returns dict with floor/base/sprint targets and decision rules.
        """
        monthly_rf = RISK_FREE_RATE / 12  # ~0.2%

        # Base: formula-driven
        monthly_vol = market_volatility / np.sqrt(12)  # Annual→monthly
        base_target = monthly_rf + max(0, sharpe_3m) * monthly_vol

        # Scale to annual target proportion
        annual_monthly = (1 + annual_target_pct / 100) ** (1 / 12) - 1
        scale_factor = annual_monthly / max(base_target, 0.001)
        base_target *= min(scale_factor, 3.0)  # Cap at 3x formula output

        # Three-tier: floor | base | sprint
        floor = max(monthly_rf, base_target * 0.3)    # At least risk-free
        sprint = base_target * 1.5                      # 50% above base

        # Account-specific adjustments
        if account == "main_paper":
            floor *= 0.8   # Explorer: lower floor (can tolerate more risk)
            sprint *= 1.3  # Explorer: higher ceiling
        else:
            floor *= 1.0   # Validator: strict floor
            sprint *= 1.0  # Validator: controlled ceiling

        return {
            "account": account,
            "formula_inputs": {
                "risk_free_monthly": round(monthly_rf * 100, 2),
                "sharpe_3m": round(sharpe_3m, 2),
                "market_vol_annual": round(market_volatility * 100, 1),
            },
            "targets": {
                "floor_pct": round(floor * 100, 2),     # 保底线
                "base_pct": round(base_target * 100, 2),  # 基准线
                "sprint_pct": round(sprint * 100, 2),    # 冲刺线
            },
            "rules": {
                "at_floor": "全军收缩: 止损-3%, 止盈+5%, 仓位×0.5",
                "at_base": "正常执行: 按标准策略运作",
                "at_sprint": "激进止盈: 放宽止盈+2%, 用利润博超额",
            },
        }

    # ================================================================
    # 2. Annual Hard Floor + Quarterly Elastic + Monthly Calibration
    # ================================================================

    def annual_protection(self, account: str,
                           ytd_return_pct: float,
                           annual_floor_pct: float = -10.0) -> dict:
        """Annual hard floor: when YTD < -5%, enter absolute defense mode."""
        result = {"defense_mode": False, "action": "正常"}

        if ytd_return_pct <= annual_floor_pct:
            result["defense_mode"] = True
            result["action"] = "触发年度硬底线 → 清仓, 仅保留现金"
        elif ytd_return_pct <= annual_floor_pct * 0.5:
            result["defense_mode"] = True
            result["action"] = "年度亏损<-5% → 绝对防御: 止损-3%, 止盈+5%, 仓位×0.3"
        elif ytd_return_pct < 0:
            result["defense_mode"] = False
            result["action"] = "年度微亏 → 收紧止损至-4%, 降低单笔仓位"

        return result

    def quarterly_elastic(self, account: str,
                           quarterly_target_pct: float,
                           quarterly_actual_pct: float,
                           months_remaining: int) -> dict:
        """Quarterly elastic target: adjust based on progress."""
        progress = quarterly_actual_pct / max(quarterly_target_pct, 0.01)

        if progress >= 1.0:
            return {"ahead": True,
                    "action": f"季度目标已达成 → 放宽止盈+2%, 剩余{months_remaining}月用利润博取超额",
                    "adjustment": {"take_profit_bonus": 0.02}}
        elif progress >= 0.7 and months_remaining >= 2:
            return {"ahead": False, "on_track": True,
                    "action": "季度进度正常, 维持标准策略"}
        elif progress < 0.3 and months_remaining == 1:
            return {"ahead": False, "on_track": False,
                    "action": "季度严重落后且仅剩1月 → 降频保护, 减少开仓, 避免冲业绩乱买",
                    "adjustment": {"max_daily_trades": 2, "position_multiplier": 0.6}}
        else:
            return {"ahead": False, "on_track": False,
                    "action": "季度进度落后 → 不开新仓, 专注处理现有持仓"}

    def monthly_calibration(self, account: str,
                             month_target_pct: float,
                             month_actual_pct: float,
                             days_elapsed: int,
                             days_in_month: int = 22) -> dict:
        """Mid-month calibration: detect drift early."""
        progress = month_actual_pct / max(month_target_pct, 0.01)
        time_passed = days_elapsed / days_in_month

        if time_passed > 0.66 and progress < 0.3:
            return {"status": "behind",
                    "action": f"已过{time_passed:.0%}时间, 仅完成{progress:.0%}目标 → 降频保护",
                    "adjustment": {"max_daily_trades": 2}}
        elif progress > 1.0 and time_passed < 0.5:
            return {"status": "ahead",
                    "action": "提前完成月度目标 → 锁利, 剩余时间仅小仓位试盘",
                    "adjustment": {"position_multiplier": 0.3, "lock_profit": True}}
        return {"status": "on_track", "action": "进度正常"}

    # ================================================================
    # 3. Capability-Linked Auto-Adjustment
    # ================================================================

    def check_capability_upgrade(self, account: str,
                                  monthly_results: list[dict]) -> dict:
        """Check if system capability has improved enough to raise targets.

        Upgrade: 3 consecutive months (actual ≥ target) AND (max_dd ≤ 80% of target_dd)
        Degrade: 2 consecutive months actual < 50% of target
        """
        if len(monthly_results) < 3:
            return {"changed": False, "reason": "数据不足(<3月)"}

        recent = monthly_results[-3:]
        on_target = all(
            r.get("actual_pct", 0) >= r.get("target_pct", 0)
            for r in recent
        )
        controlled_dd = all(
            abs(r.get("max_drawdown_pct", 0)) <= abs(r.get("target_dd_pct", 1)) * 0.8
            for r in recent
        )

        if on_target and controlled_dd:
            return {
                "changed": True,
                "direction": "upgrade",
                "reason": "连续3月达标+回撤可控 → 能力升级",
                "annual_target_adjustment": 1.08,  # +8%
                "dead_money_threshold_boost": 0.01,  # 盈利<2% → <3%
            }

        # Degrade check
        recent2 = monthly_results[-2:]
        underperforming = all(
            r.get("actual_pct", 0) < r.get("target_pct", 0) * 0.5
            for r in recent2
        )
        if underperforming:
            return {
                "changed": True,
                "direction": "degrade",
                "reason": "连续2月收益不足目标50% → 降级保护",
                "monthly_target_adjustment": 0.8,  # -20%
                "position_multiplier": 0.7,
            }

        return {"changed": False, "reason": "能力稳定"}

    # ================================================================
    # 4. Dual-Account Differentiated Targets
    # ================================================================

    def get_account_profile(self, account: str) -> dict:
        """Return target profile for each account type."""
        profiles = {
            "main_paper": {
                "name": "探索者(5万)",
                "annual_target_range": (50, 80),     # +50% ~ +80%
                "monthly_dd_tolerance": -0.08,        # -8% tolerated
                "on_target_action": "锁利 → 剩余时间侦察兵模式(极小仓位试盘)",
                "behind_action": "放宽止盈至+15%, 加换手率, 以量补价",
                "role": "高弹性探索, 验证新策略",
            },
            "portfolio_2": {
                "name": "验证者(50万)",
                "annual_target_range": (25, 30),      # +25% ~ +30%
                "monthly_dd_tolerance": -0.03,         # -3% strict cap
                "on_target_action": "分红模式 → 超额利润提出, 初始本金继续运作",
                "behind_action": "绝不放宽风控, 接受现实, 等待市场转暖",
                "role": "稳健复利, 保护本金",
            },
        }
        return profiles.get(account, profiles["portfolio_2"])

    # ================================================================
    # 5. Monthly Target Output (execution template)
    # ================================================================

    def monthly_target_sheet(self, account: str,
                              sharpe_3m: float,
                              market_vol: float,
                              ytd_return: float,
                              quarterly_progress: float,
                              days_elapsed: int) -> dict:
        """Generate complete monthly target sheet for execution."""
        profile = self.get_account_profile(account)
        target = self.calculate_monthly_target(
            account, sharpe_3m, market_vol,
            annual_target_pct=profile["annual_target_range"][1],
        )
        annual = self.annual_protection(account, ytd_return)
        monthly = self.monthly_calibration(
            account,
            target["targets"]["base_pct"],
            ytd_return,  # approximate
            days_elapsed,
        )

        return {
            "account": account,
            "profile": profile,
            "formula": target["formula_inputs"],
            "target_range": target["targets"],
            "execution_rules": target["rules"],
            "annual_defense": annual,
            "monthly_status": monthly,
            "generated_at": str(date.today()),
        }
