"""Dynamic Frequency Engine v3 — K-coefficient driven, dual-account differentiated.

K = market_factor×0.4 + target_urgency×0.3 + signal_density×0.3

Modes:
  K > 0.7: Aggressive — 200-300% turnover, 8-12 positions
  K 0.4-0.7: Balanced — 100-150% turnover, 4-6 positions
  K < 0.4: Conservative — <50% turnover, 2-3 positions, may empty

Dual-account:
  Explorer(5万): Always high-frequency — detector/scout role
  Validator(50万): K-adaptive — executor/harvester role

Hard protections:
  - Time decay: recent 1mo=1.0, 6mo ago=0.2
  - Drift cap: max ±200% frequency change month-over-month
  - Daily hard cap: max 10 trades/day regardless of K
"""

import json, math, sqlite3, re
from datetime import date, datetime, timedelta
from typing import Optional

import numpy as np

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class FrequencyEngine:
    """K-coefficient dynamic frequency with dual-account differentiation."""

    def __init__(self, minute_db_path: str = None):
        if minute_db_path:
            self.minute_db = minute_db_path
        else:
            self.minute_db = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
        self._memory = None  # Lazy-cached AgentMemory instance
        self._config: dict = {}
        self._last_month_freq: float = 1.0  # For drift cap
        self._monthly_trades: dict[str, int] = {"main_paper": 0, "portfolio_2": 0}
        self._daily_trades: dict[str, int] = {"main_paper": 0, "portfolio_2": 0}
        self._signal_queue: int = 0
        self._position_count: dict[str, int] = {"main_paper": 0, "portfolio_2": 0}
        self._history: list[dict] = []  # Track K values over time

    # ================================================================
    # K-Coefficient Calculation
    # ================================================================

    def assess_environment(self) -> dict:
        """Compute K = market×0.4 + target×0.3 + signal_density×0.3"""
        market = self._market_factor()
        target = self._target_urgency()
        signal = self._signal_density()

        K_raw = market * 0.4 + target * 0.3 + signal * 0.3

        # ── Drift cap: ±200% from last month ──
        K = max(self._last_month_freq * 0.33, min(self._last_month_freq * 3.0, K_raw))
        drift_applied = abs(K - K_raw) > 0.01

        # ── Mode classification ──
        if K > 0.7:
            mode = "aggressive"
            monthly_turnover = "200-300%"
            max_positions = 12
            max_daily_trades = 10
        elif K > 0.4:
            mode = "balanced"
            monthly_turnover = "100-150%"
            max_positions = 6
            max_daily_trades = 5
        else:
            mode = "conservative"
            monthly_turnover = "<50%"
            max_positions = 3
            max_daily_trades = 2

        config = {
            "K_coefficient": round(K, 3),
            "K_raw": round(K_raw, 3),
            "drift_capped": drift_applied,
            "mode": mode,
            "monthly_turnover": monthly_turnover,
            "max_positions": max_positions,
            "max_daily_trades": max_daily_trades,
            "components": {
                "market_factor": round(market, 3),
                "target_urgency": round(target, 3),
                "signal_density": round(signal, 3),
            },
            "assessed_at": str(date.today()),
        }
        self._config = config
        self._history.append({"date": str(date.today()), "K": K, "mode": mode})
        if len(self._history) > 60:
            self._history = self._history[-60:]
        return config

    # ================================================================
    # Three Factors
    # ================================================================

    def _market_factor(self) -> float:
        """Market state → 0-1 scale.

        1.0 = trending bull (low frequency — hold tight)
        0.5 = ranging (high frequency — flip)
        0.0 = panic (no frequency — survive)
        """
        trend = self._detect_trend()
        vol = self._get_market_volatility()
        adv_ratio = self._get_advance_ratio()

        # Strong trend (>5%) → prefer holding, reduce frequency
        if abs(trend) > 0.05:
            trend_score = 0.3  # Low frequency signal
        elif abs(trend) > 0.02:
            trend_score = 0.5
        else:
            trend_score = 0.8  # Range-bound → high frequency

        # Panic (>4% vol) → minimal
        if vol > 0.04:
            vol_score = 0.0
        elif vol > 0.025:
            vol_score = 0.3
        else:
            vol_score = 0.7

        # Breadth
        if 0.4 <= adv_ratio <= 0.6:
            breadth_score = 1.0  # Perfect for high-freq range trading
        else:
            breadth_score = 0.5

        # Time-weighted: recent data matters more
        return round(trend_score * 0.4 + vol_score * 0.3 + breadth_score * 0.3, 3)

    def _target_urgency(self) -> float:
        """Goal progress → urgency score.

        1.0 = far behind (must increase frequency to catch up)
        0.5 = on track
        0.0 = far ahead (decrease frequency, protect profits)
        """
        try:
            from src.data.storage.database import get_session
            from src.data.storage.models import SimPortfolio, SimPosition
            s = get_session()
            total_ret = 0.0
            for name in ["main_paper", "portfolio_2"]:
                p = s.query(SimPortfolio).filter(SimPortfolio.name == name).first()
                if p:
                    pos = s.query(SimPosition).filter(
                        SimPosition.portfolio_id == p.id,
                        SimPosition.total_qty > 0,
                    ).all()
                    pos_val = sum((x.market_value or 0) for x in pos)
                    total = p.cash + pos_val
                    ret = (total / p.initial_capital - 1) if (p.initial_capital and p.initial_capital > 0) else 0
                    total_ret += ret
            s.close()

            # Month progress: day of month vs return
            today = date.today()
            days_elapsed = today.day
            monthly_target = 0.03  # 3% monthly target
            progress = total_ret / max(monthly_target, 0.001)
            time_passed = days_elapsed / 22

            if progress < time_passed * 0.5:
                return 0.9  # Far behind → urgency
            elif progress > time_passed * 1.5:
                return 0.1  # Far ahead → protect
            elif progress > time_passed:
                return 0.3  # Slightly ahead → reduce
            else:
                return 0.5  # On track
        except Exception:
            pass
        return 0.5

    def _signal_density(self) -> float:
        """Signal quality and density → 0-1.

        1.0 = many medium-confidence signals (5-8 stocks 70-85%) → high freq
        0.5 = few signals → maintain
        0.0 = too many high-confidence (>10 stocks >90%) → concentrate, reduce freq
        """
        queue = self._signal_queue or self._estimate_signal_count()

        if queue == 0:
            return 0.3  # No signals → conserve
        elif 5 <= queue <= 8:
            return 1.0  # Sweet spot: enough signals to diversify
        elif queue > 10:
            return 0.4  # Too many → merge, don't dilute
        elif queue <= 2:
            return 0.3  # Too few → conserve
        else:
            return 0.6

    # ================================================================
    # Dual-Account Decision
    # ================================================================

    def should_trade(self, signal_confidence: float, account: str = "main_paper",
                      current_positions: int = 0) -> dict:
        """Account-differentiated trade approval.

        Explorer: always high-frequency (scout role)
        Validator: K-adaptive (harvester role)
        """
        if not self._config:
            self.assess_environment()
        cfg = self._config
        is_explorer = account == "main_paper"

        # ── Explorer: always high-frequency ──
        if is_explorer:
            daily_max = 5  # Scout — many small probes
            if current_positions >= 20:
                return {"approved": False, "reason": "探索者持仓≥20只→饱和"}
            if self._daily_trades.get(account, 0) >= daily_max:
                return {"approved": False, "reason": f"探索者今日已达{daily_max}笔上限"}
            if signal_confidence < 0.45:  # Lower bar for explorer
                return {"approved": False, "reason": f"探索者门槛: 置信度{signal_confidence:.0%}<45%"}
            return {
                "approved": True,
                "position_multiplier": 0.15,  # Small positions for scouting
                "role": "scout",
                "daily_remaining": daily_max - self._daily_trades.get(account, 0),
            }

        # ── Validator: K-adaptive ──
        daily_max = min(10, cfg["max_daily_trades"])
        if self._daily_trades.get(account, 0) >= daily_max:
            return {"approved": False, "reason": f"验证者今日已达{daily_max}笔(硬性封顶)"}
        if current_positions >= cfg["max_positions"]:
            return {"approved": False, "reason": f"验证者持仓≥{cfg['max_positions']}只→禁止开仓"}
        # Note: removed hardcoded ">= 8" check — use cfg["max_positions"] only
        # Aggressive mode allows 12, balanced 6, conservative 3

        # K-based confidence threshold
        if cfg["mode"] == "aggressive":
            min_conf = 0.50
        elif cfg["mode"] == "balanced":
            min_conf = 0.55
        else:
            min_conf = 0.70

        if signal_confidence < min_conf:
            return {"approved": False, "reason": f"K={cfg['K_coefficient']:.2f}模式{cfg['mode']}→门槛{min_conf:.0%}"}

        return {
            "approved": True,
            "position_multiplier": 1.0 if cfg["mode"] == "aggressive" else 0.8 if cfg["mode"] == "balanced" else 0.5,
            "role": "harvester",
            "daily_remaining": daily_max - self._daily_trades.get(account, 0),
            "K_mode": cfg["mode"],
        }

    def record_trade(self, account: str = "main_paper"):
        self._monthly_trades[account] = self._monthly_trades.get(account, 0) + 1
        self._daily_trades[account] = self._daily_trades.get(account, 0) + 1

    def reset_daily(self):
        self._daily_trades = {"main_paper": 0, "portfolio_2": 0}

    def update_positions(self, small: int, large: int):
        self._position_count["main_paper"] = small
        self._position_count["portfolio_2"] = large

    def update_signal_queue(self, count: int):
        self._signal_queue = count

    # ================================================================
    # Monthly Drift + History
    # ================================================================

    def monthly_reset(self, last_month_K: float = None):
        """Record last month's K for drift cap on new month."""
        if last_month_K is not None:
            self._last_month_freq = last_month_K
        else:
            self._last_month_freq = self._config.get("K_coefficient", 1.0)
        self._monthly_trades = {"main_paper": 0, "portfolio_2": 0}
        logger.info("Monthly reset: last_K=%.2f", self._last_month_freq)

    # ================================================================
    # Internal Metrics (time-decayed)
    # ================================================================

    def _detect_trend(self) -> float:
        try:
            with sqlite3.connect(self.minute_db) as conn:
                cur = conn.execute(
                    "SELECT substr(timestamp,1,10) as d, AVG(close) FROM minute_bars "
                    "WHERE code='000001' AND timestamp >= ? GROUP BY d ORDER BY d",
                    (str(date.today() - timedelta(days=30)),)
                )
                closes = [r[1] for r in cur.fetchall() if r[1]]
            if len(closes) >= 5:
                # Time-decayed slope: recent days weighted higher
                n = len(closes)
                weights = np.array([max(0.2, 1.0 - 0.8 * (n - i) / n) for i in range(n)])
                weighted_avg = np.average(closes[-5:], weights=weights[-5:])
                old_avg = np.average(closes[:5], weights=weights[:5])
                return (weighted_avg / max(old_avg, 0.01) - 1)
        except Exception:
            pass
        return 0.0

    def _get_market_volatility(self) -> float:
        try:
            with sqlite3.connect(self.minute_db) as conn:
                cur = conn.execute(
                    "SELECT close FROM minute_bars WHERE code='000001' "
                    "AND timestamp LIKE ? ORDER BY timestamp",
                    (str(date.today()) + "%",)
                )
                prices = [r[0] for r in cur.fetchall()]
            if len(prices) >= 10:
                rets = np.diff(np.log(prices))
                return float(np.std(rets) * np.sqrt(240))
        except Exception:
            pass
        return 0.02

    def _get_advance_ratio(self) -> float:
        try:
            with sqlite3.connect(self.minute_db) as conn:
                cur = conn.execute(
                    "SELECT AVG(CASE WHEN ret_1d>0 THEN 1.0 ELSE 0.0 END) FROM daily_factor "
                    "WHERE trade_date=?", (str(date.today()),)
                )
                row = cur.fetchone()
            if row and row[0]:
                return float(row[0])
        except Exception:
            pass
        return 0.5

    def _estimate_signal_count(self) -> int:
        try:
            if self._memory is None:
                from src.agent.memory import AgentMemory
                self._memory = AgentMemory()
            recent = self._memory.get_recent(limit=10, category="trade_decision")
            for r in recent:
                c = str(r.get("content", ""))
                m2 = re.search(r"Generated (\d+) signals", c)
                if m2:
                    return int(m2.group(1))
        except Exception:
            pass
        return 0

    def get_status(self) -> dict:
        return {
            "K": self._config.get("K_coefficient", "?"),
            "mode": self._config.get("mode", "?"),
            "daily_trades": dict(self._daily_trades),
            "monthly_trades": dict(self._monthly_trades),
            "positions": dict(self._position_count),
            "signal_queue": self._signal_queue,
            "last_month_K": round(self._last_month_freq, 2),
        }
