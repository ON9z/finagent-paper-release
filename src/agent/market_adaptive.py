"""Market-Adaptive Parameters — dynamic thresholds based on current conditions.

Replaces fixed thresholds with adaptive ones that respond to:
1. ADX trend strength (BULL/BEAR/RANGING/TRANSITION)
2. Intraday volatility (ATR-based)
3. Time-of-day (opening/closing behavior)
4. Sector rotation strength
"""

import math
import os
from datetime import datetime, time as dt_time
from typing import Optional

import numpy as np


class MarketAdaptive:
    """Dynamic parameter generator based on real-time market conditions.

    Loads thresholds from config (default.yaml → analysis.adaptive), with
    hardcoded fallbacks matching the original values.
    """

    def __init__(self):
        self._last_adx: Optional[float] = None
        self._last_regime: str = "RANGING"
        self._load_config()

    def _load_config(self):
        """Load adaptive parameters from config, with fallbacks."""
        try:
            from src.utils.config_loader import get_config
            cfg = get_config()
            adaptive = cfg.get("analysis.adaptive") or cfg.get("analysis", {}).get("adaptive", {})
            sig = adaptive.get("signal_thresholds", {})
            risk = adaptive.get("risk_params", {})
            lr = adaptive.get("learning_rate", {})

            # Also try loading from learning_params.yaml (lowercase keys)
            try:
                import yaml
                from pathlib import Path
                lp_path = Path(__file__).parent.parent.parent / "config" / "learning_params.yaml"
                if lp_path.exists():
                    with open(lp_path, "r", encoding="utf-8") as f:
                        lp = yaml.safe_load(f) or {}
                    lp_sig = lp.get("signal_thresholds", {})
                    lp_risk = lp.get("risk_params", {})
                    lp_lr = lp.get("learning_rate", {})
                    # learning_params uses lowercase keys; merge into config values
                    for regime_key in ("weak_bull", "weak_bear", "ranging"):
                        lp_entry = lp_sig.get(regime_key, {})
                        if lp_entry:
                            upper_key = regime_key.upper()
                            if upper_key not in sig:
                                sig[upper_key] = lp_entry
                    if lp_risk:
                        for k in ("stop_loss_pct", "take_profit_pct", "max_daily_trades",
                                  "max_drawdown_halt", "cooldown_after_losses"):
                            if k in lp_risk and k not in risk:
                                risk[k] = lp_risk[k]
                    if lp_lr:
                        for k in ("signal_confidence_adjust", "strategy_weight_adjust", "wisdom_boost"):
                            if k in lp_lr and k not in lr:
                                lr[k] = lp_lr[k]
            except Exception:
                pass  # learning_params.yaml is optional; default.yaml is primary

            # Signal thresholds per regime (UPPERCASE keys from default.yaml,
            # fallback to lowercase from learning_params.yaml)
            self._sig_thresholds = {
                "WEAK_BULL": sig.get("WEAK_BULL") or sig.get("weak_bull") or {"min_change_pct": 0.8, "min_confidence": 0.45, "position_size_pct": 0.10, "max_positions": 5},
                "WEAK_BEAR": sig.get("WEAK_BEAR") or sig.get("weak_bear") or {"min_change_pct": 2.0, "min_confidence": 0.55, "position_size_pct": 0.05, "max_positions": 3},
                "RANGING": sig.get("RANGING") or sig.get("ranging") or {"min_change_pct": 1.0, "min_confidence": 0.50, "position_size_pct": 0.08, "max_positions": 4},
            }
            # Risk params
            self._stop_loss_pct = risk.get("stop_loss_pct", 0.05)
            self._take_profit_pct = risk.get("take_profit_pct", 0.15)
            self._max_daily_trades = risk.get("max_daily_trades", 5)
            self._max_drawdown_halt = risk.get("max_drawdown_halt", 0.15)
            self._cooldown_after_losses = risk.get("cooldown_after_losses", 3)
            # Learning rates
            self._conf_adjust = lr.get("signal_confidence_adjust", 0.05)
            self._weight_adjust = lr.get("strategy_weight_adjust", 0.1)
            self._wisdom_boost = lr.get("wisdom_boost", 0.03)
        except Exception:
            self._set_fallbacks()

    def _set_fallbacks(self):
        """Hardcoded fallback values (original defaults)."""
        self._sig_thresholds = {
            "WEAK_BULL": {"min_change_pct": 0.8, "min_confidence": 0.45, "position_size_pct": 0.10, "max_positions": 5},
            "WEAK_BEAR": {"min_change_pct": 2.0, "min_confidence": 0.55, "position_size_pct": 0.05, "max_positions": 3},
            "RANGING": {"min_change_pct": 1.0, "min_confidence": 0.50, "position_size_pct": 0.08, "max_positions": 4},
        }
        self._stop_loss_pct = 0.05
        self._take_profit_pct = 0.15
        self._max_daily_trades = 5
        self._max_drawdown_halt = 0.15
        self._cooldown_after_losses = 3
        self._conf_adjust = 0.05
        self._weight_adjust = 0.1
        self._wisdom_boost = 0.03

    def update_regime(self, adx: float, di_plus: float, di_minus: float):
        """Update market regime from ADX calculation.

        NOTE: Internal regime names (BULL/BEAR/RANGING/TRANSITION) use
        simplified ADX-based naming. These are mapped to the full 5-mode
        system (STRONG_BULL/WEAK_BULL/etc) in buy_threshold()/sell_threshold()
        via a regime_map dict. This is intentional — ADX alone cannot
        distinguish STRONG from WEAK; it delegates to detect_regime() for
        the full 5-mode classification.
        """
        self._last_adx = adx
        if adx > 25:
            self._last_regime = "BULL" if di_plus > di_minus else "BEAR"
        elif adx < 20:
            self._last_regime = "RANGING"
        else:
            self._last_regime = "TRANSITION"

    @property
    def regime(self) -> str:
        return self._last_regime

    # ================================================================
    # Dynamic Buy Thresholds
    # ================================================================

    def buy_threshold(self) -> float:
        """Minimum % change to generate a BUY signal. Loaded from config."""
        if self._last_regime in ("BULL",):
            return self._sig_thresholds.get("WEAK_BULL", {}).get("min_change_pct", 0.8)
        elif self._last_regime in ("BEAR",):
            return self._sig_thresholds.get("WEAK_BEAR", {}).get("min_change_pct", 2.0)
        else:
            return self._sig_thresholds.get("RANGING", {}).get("min_change_pct", 1.0)

    def sell_threshold(self) -> float:
        """Minimum % change to generate a SELL signal. Loaded from config."""
        # Inverse of buy: BEAR sells easier (lower threshold), BULL sells harder
        if self._last_regime in ("BULL",):
            return self._sig_thresholds.get("WEAK_BULL", {}).get("min_change_pct", 0.8) * 3.0
        elif self._last_regime in ("BEAR",):
            return self._sig_thresholds.get("WEAK_BEAR", {}).get("min_change_pct", 2.0) * 0.75
        else:
            return self._sig_thresholds.get("RANGING", {}).get("min_change_pct", 1.0) * 1.5

    def min_confidence(self) -> float:
        """Minimum confidence to act. Loaded from config."""
        regime_map = {"BULL": "WEAK_BULL", "BEAR": "WEAK_BEAR"}
        key = regime_map.get(self._last_regime, "RANGING")
        return self._sig_thresholds.get(key, {}).get("min_confidence", 0.50)

    def position_size_pct(self) -> float:
        """% of portfolio per trade. Loaded from config."""
        regime_map = {"BULL": "WEAK_BULL", "BEAR": "WEAK_BEAR"}
        key = regime_map.get(self._last_regime, "RANGING")
        return self._sig_thresholds.get(key, {}).get("position_size_pct", 0.08)

    # ================================================================
    # Time-of-Day Adjustment
    # ================================================================

    @staticmethod
    def session_multiplier() -> float:
        """Adjust confidence based on time of day.
        Opening: cautious. Mid-day: normal. Closing rush: aggressive."""
        now = datetime.now().time()
        if dt_time(9, 30) <= now <= dt_time(10, 0):
            return 0.7  # Opening volatile
        elif dt_time(14, 30) <= now <= dt_time(15, 0):
            return 1.2  # Closing rush
        elif dt_time(11, 0) <= now <= dt_time(11, 30):
            return 0.9  # Pre-lunch
        return 1.0

    # ================================================================
    # Volatility Adjustment
    # ================================================================

    def volatility_adj(self, recent_changes: list[float]) -> float:
        """Adjust position size based on recent volatility.
        High vol → smaller positions. Low vol → slightly larger."""
        if len(recent_changes) < 5:
            return 1.0
        std = np.std(recent_changes)
        if std > 3.0:
            return 0.5  # Very volatile → half size
        elif std > 2.0:
            return 0.7
        elif std < 0.5:
            return 1.2  # Low vol → can size up slightly
        return 1.0

    # ================================================================
    # Sector Rotation Strength
    # ================================================================

    @staticmethod
    def sector_confidence(sector_changes: dict) -> float:
        """Boost confidence when sector trends are clear.
        Strong rotation: many sectors moving together → higher confidence."""
        if not sector_changes:
            return 1.0
        avg_abs = np.mean([abs(c) for c in sector_changes.values()])
        if avg_abs > 2.0:
            return 1.15  # Strong sector moves → more conviction
        elif avg_abs < 0.5:
            return 0.85  # Weak sector moves → less conviction
        return 1.0

    # ================================================================
    # Config persistence
    # ================================================================

    def save_learning_params(self, perf_metrics: dict = None):
        """Persist current adaptive parameters to learning_params.yaml.

        Called after weekly reflection to sync learned parameters back to config.
        """
        try:
            import yaml
            from pathlib import Path
            config_path = Path(__file__).parent.parent.parent / "config" / "learning_params.yaml"

            # Build updated config
            data = {
                "signal_thresholds": {
                    "weak_bull": self._sig_thresholds.get("WEAK_BULL", {}),
                    "weak_bear": self._sig_thresholds.get("WEAK_BEAR", {}),
                    "ranging": self._sig_thresholds.get("RANGING", {}),
                },
                "risk_params": {
                    "stop_loss_pct": self._stop_loss_pct,
                    "take_profit_pct": self._take_profit_pct,
                    "max_daily_trades": self._max_daily_trades,
                    "max_drawdown_halt": self._max_drawdown_halt,
                    "cooldown_after_losses": self._cooldown_after_losses,
                },
                "learning_rate": {
                    "signal_confidence_adjust": self._conf_adjust,
                    "strategy_weight_adjust": self._weight_adjust,
                    "wisdom_boost": self._wisdom_boost,
                },
            }
            # Preserve performance metrics if provided, otherwise read existing
            if perf_metrics:
                data["performance"] = perf_metrics
            elif os.path.exists(config_path):
                try:
                    with open(config_path, "r", encoding="utf-8") as f:
                        existing = yaml.safe_load(f) or {}
                    data["performance"] = existing.get("performance", {
                        "recent_win_rate": 0.5, "recent_sharpe": 0.0,
                        "total_trades": 0, "winning_trades": 0,
                    })
                except Exception:
                    data["performance"] = {
                        "recent_win_rate": 0.5, "recent_sharpe": 0.0,
                        "total_trades": 0, "winning_trades": 0,
                    }
            else:
                data["performance"] = {
                    "recent_win_rate": 0.5, "recent_sharpe": 0.0,
                    "total_trades": 0, "winning_trades": 0,
                }

            with open(config_path, "w", encoding="utf-8") as f:
                yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        except Exception:
            pass  # Non-critical: config save failure shouldn't break trading


# Global instance (thread-safe singleton)
_adaptive: Optional[MarketAdaptive] = None
_adaptive_lock = __import__('threading').Lock()


def get_adaptive() -> MarketAdaptive:
    global _adaptive
    if _adaptive is None:
        with _adaptive_lock:
            if _adaptive is None:  # Double-checked locking
                _adaptive = MarketAdaptive()
    return _adaptive
