"""Advanced Trading Framework — MAB, Money Flow, Crowding, Core-Satellite.

1. Multi-Armed Bandit: Dynamic strategy selection (explore vs exploit)
2. Money Flow: Big order detection from volume/price patterns
3. Crowding Monitor: Over-concentration warning
4. Core-Satellite: Risk allocation framework
"""

import math
import random
from datetime import date, datetime, timedelta
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


# ================================================================
# 1. Multi-Armed Bandit — Dynamic Strategy Selection
# ================================================================

class MultiArmedBandit:
    """Upper Confidence Bound (UCB) strategy selection.
    Balances explore (try new strategies) vs exploit (use best known).

    Each strategy = an "arm". UCB = avg_reward + sqrt(2*ln(total_pulls)/arm_pulls)

    Small account (50K): more exploration (higher c)
    Large account (500K): more exploitation (lower c)
    """

    def __init__(self, strategy_names: list[str], exploration_c: float = 1.0):
        self.strategies = {name: {"pulls": 0, "total_reward": 0.0, "avg_reward": 0.0}
                          for name in strategy_names}
        self.total_pulls = 0
        self.c = exploration_c  # Exploration coefficient
        self._decay_factor = 0.95  # Recent rewards matter more

    def select_strategy(self) -> str:
        """Select best strategy using UCB formula."""
        self.total_pulls += 1

        best_score = -1
        best_strategy = None

        for name, stats in self.strategies.items():
            if stats["pulls"] == 0:
                # Never tried → explore immediately
                return name

            # UCB = exploitation + exploration
            exploitation = stats["avg_reward"]
            exploration = self.c * math.sqrt(
                2 * math.log(self.total_pulls) / stats["pulls"]
            )
            score = exploitation + exploration

            if score > best_score:
                best_score = score
                best_strategy = name

        return best_strategy

    def update(self, strategy_name: str, reward: float):
        """Update strategy performance after a trade completes."""
        if strategy_name not in self.strategies:
            return
        stats = self.strategies[strategy_name]
        stats["pulls"] += 1
        # Exponential moving average of reward (recent > old)
        stats["total_reward"] = (stats["total_reward"] * self._decay_factor +
                                reward * (1 - self._decay_factor))
        # EMA IS the weighted average — no division needed
        stats["avg_reward"] = stats["total_reward"]
        stats["avg_reward"] = max(-1.0, min(2.0, stats["avg_reward"]))

    def get_weights(self) -> dict:
        """Get normalized strategy weights for signal combination."""
        total = sum(s["avg_reward"] + 0.1 for s in self.strategies.values())
        if total <= 0:
            return {n: 1.0/len(self.strategies) for n in self.strategies}
        return {n: (s["avg_reward"] + 0.1) / total
                for n, s in self.strategies.items()}

    def get_stats(self) -> dict:
        return {
            name: {
                "pulls": s["pulls"],
                "avg_reward": round(s["avg_reward"], 3),
                "weight": round(self.get_weights().get(name, 0), 3),
            }
            for name, s in self.strategies.items()
        }


# ================================================================
# 2. Money Flow Detector — Big Order Analysis
# ================================================================

class MoneyFlowDetector:
    """Detect institutional activity from volume/price patterns.
    No need for Level-2 data — infers from public OHLCV.

    Signals:
    - Volume spike (>2x 20-day avg) + price up = institutional buying
    - Volume spike + price down = institutional selling
    - High volume + narrow range = accumulation/distribution
    """

    @staticmethod
    def detect(price: float, volume: float, avg_volume: float,
               price_change: float, turnover: float = 0) -> dict:
        """Single-stock money flow analysis."""
        signals = []

        # Volume spike detection
        vol_ratio = volume / avg_volume if avg_volume > 0 else 1.0

        if vol_ratio > 2.0 and price_change > 1.0:
            signals.append({
                "type": "主力买入",
                "strength": min(1.0, (vol_ratio - 1) / 3),
                "reason": f"放量{vol_ratio:.1f}倍+涨{price_change:+.1f}%",
            })
        elif vol_ratio > 2.0 and price_change < -1.0:
            signals.append({
                "type": "主力卖出",
                "strength": min(1.0, (vol_ratio - 1) / 3),
                "reason": f"放量{vol_ratio:.1f}倍+跌{price_change:+.1f}%",
            })
        elif vol_ratio > 1.5 and abs(price_change) < 0.5:
            signals.append({
                "type": "疑似吸筹/出货",
                "strength": 0.3,
                "reason": f"放量{vol_ratio:.1f}倍+窄幅{price_change:+.1f}%",
            })

        # High turnover (>5%) = active trading
        if turnover > 5:
            signals.append({
                "type": "高换手",
                "strength": min(0.5, turnover / 20),
                "reason": f"换手率{turnover:.1f}%",
            })

        return {
            "signals": signals,
            "vol_ratio": round(vol_ratio, 1),
            "net_score": round(
                sum(s["strength"] * (1 if "买" in s["type"] else -0.5)
                    for s in signals), 2
            ),
        }


# ================================================================
# 3. Crowding Monitor — Over-Concentration Warning
# ================================================================

class LiquidityFilter:
    """P3: Prevent large orders from moving the market.
    If order size > 2% of daily avg volume → downgrade to observe-only."""

    @staticmethod
    def check(order_amount: float, avg_daily_amount: float,
              account_size: str = "small") -> dict:
        """Check if trade is too large for current liquidity.
        Large account (>100K): 2% threshold. Small account: 5% threshold."""
        threshold = 0.02 if account_size == "large" else 0.05
        if avg_daily_amount <= 0:
            return {"blocked": False, "reason": ""}
        impact_pct = order_amount / avg_daily_amount
        if impact_pct > threshold:
            return {"blocked": True,
                    "reason": f"流动性不足(冲击{impact_pct:.1%}>{threshold:.0%})→仅小账户试仓"}
        return {"blocked": False, "reason": ""}


class CrowdingMonitor:
    """Detect when too many signals/positions concentrate on same stock/sector.
    Crowding = higher risk of reversal."""

    @staticmethod
    def check_crowding(signals: list[dict],
                      positions: list[dict]) -> dict:
        """Check if signals are crowding into the same stocks."""
        symbol_count = {}
        for sig in signals:
            sym = sig.get("symbol", "")
            symbol_count[sym] = symbol_count.get(sym, 0) + 1

        # Check if >3 signals point to same stock
        crowded = [(sym, cnt) for sym, cnt in symbol_count.items() if cnt >= 3]

        # Check sector concentration
        sectors = {}
        for pos in positions:
            # Rough sector by code prefix
            code = pos.get("symbol", "")
            if code and code[0] in ('6', '5'):
                sec = "上海"
            elif code and code[0] in ('0', '3'):
                sec = "深圳"
            else:
                sec = "其他"
            sectors[sec] = sectors.get(sec, 0) + (pos.get("value", 0) or 0)

        total_value = sum(sectors.values()) or 1
        max_sector_pct = max(sectors.values()) / total_value if sectors else 0

        warnings = []
        if crowded:
            warnings.append(f"信号拥挤: {', '.join(f'{s}x{cnt}' for s,cnt in crowded)}")
        if max_sector_pct > 0.4:
            warnings.append(f"板块集中度{max_sector_pct:.0%}>40%，需分散")

        return {
            "crowded_symbols": crowded,
            "max_sector_pct": round(max_sector_pct, 2),
            "warnings": warnings,
            "is_safe": len(warnings) == 0,
        }


# ================================================================
# 4. Core-Satellite Framework
# ================================================================

class CoreSatellite:
    """Risk allocation: Core (70%) = stable, Satellite (30%) = aggressive.

    Core strategies: momentum, mean_reversion, value_investing
    Satellite strategies: event_driven, chart_patterns, random_exploration

    Small account: 60/40 (more satellite for growth)
    Large account: 80/20 (more core for stability)
    """

    CORE_STRATEGIES = ["momentum", "mean_reversion", "value_investing"]
    SATELLITE_STRATEGIES = ["event_driven", "chart_pattern", "random_explore"]

    def __init__(self, account_size: str = "small"):
        if account_size == "small":
            self.core_pct = 0.60
            self.satellite_pct = 0.40
        else:
            self.core_pct = 0.80
            self.satellite_pct = 0.20

    def allocate_risk(self, total_risk: float) -> dict:
        """Split risk budget between core and satellite."""
        return {
            "core": round(total_risk * self.core_pct, 0),
            "satellite": round(total_risk * self.satellite_pct, 0),
        }

    def classify_signal(self, signal: dict) -> str:
        """Classify a signal as core or satellite."""
        strategy = signal.get("strategy_name", "")
        if strategy in self.CORE_STRATEGIES:
            return "core"
        if strategy in self.SATELLITE_STRATEGIES:
            return "satellite"
        # Chart pattern signals and anomaly signals = satellite (higher risk/reward)
        source = signal.get("source", "")
        strategy = signal.get("strategy_name", "")
        if source in ("chart_math", "anomaly", "random_explore") or strategy in self.SATELLITE_STRATEGIES:
            return "satellite"
        return "core"

    def filter_for_account(self, signals: list[dict],
                          account_size: str) -> list[dict]:
        """Filter signals based on account risk profile."""
        if account_size == "large":
            # Large account: only core + high-confidence satellite
            return [s for s in signals
                   if self.classify_signal(s) == "core"
                   or s.get("confidence", 0) >= 0.65]
        else:
            # Small account: everything passes
            return signals
