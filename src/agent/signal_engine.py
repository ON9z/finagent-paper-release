"""Unified Signal Engine — ONE pipeline, no conflicts.

Merges all signal sources with clear priority:
  Layer 1: Momentum signals (base, always on)
  Layer 2: Anomaly signals (statistical outliers)
  Layer 3: Chart math signals (pattern-based, small account only)
  Layer 4: AI advantage signals (forming patterns, breakout prediction)

Applies modifiers in FIXED order (no cancellation):
  1. Position limit filter (hard reject)
  2. History adjustment (±confidence)
  3. Crowding penalty (soft reduce)
  4. Wisdom boost (soft increase)
  5. Confidence cap (90% max, 5% min)
  6. Final score normalization

This replaces scattered logic in daemon + orchestrator.
"""

from datetime import date, timedelta

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# Signal priority weights (higher = more important)
PRIORITY = {
    "momentum": 1.0,       # Base strategy
    "anomaly": 0.6,        # Statistical outlier — interesting but noisy
    "chart_math": 0.8,     # Mathematical pattern — more reliable
    "ai_forming": 0.7,     # Forming pattern — early but uncertain
    "random_explore": 0.3, # Random exploration — low priority
}


class SignalEngine:
    """Unified signal generation + filtering pipeline.
    Ensures no conflicts, no redundancy, clean logic flow."""

    def __init__(self, account_size: str = "small"):
        self.account_size = account_size
        self._held_cache = None       # Cached held positions
        self._held_cache_time = 0.0   # Unix timestamp of last cache refresh

    # ================================================================
    # Layer 1: Momentum signals (from daemon snapshot)
    # ================================================================

    @staticmethod
    def generate_momentum(quotes, regime: str, session: str = "normal") -> list[dict]:
        """Generate momentum-based signals from quote snapshot."""
        signals = []
        session_mult = {"opening_volatile": 0.7, "closing_rush": 1.1,
                       "normal_trading": 1.0}.get(session, 1.0)

        for _, r in quotes.iterrows():
            try:
                code = str(r["code"]); chg = float(r["change_pct"])
                price = float(r["price"]); vol = float(r.get("volume", 0))
            except (ValueError, TypeError, KeyError):
                continue  # Skip rows with bad/non-numeric data
            if price > 200 or price < 3: continue
            has_vol = vol > 0 and float(r.get("amount", 0)) > 1e7
            is_etf = code[0] in ("1", "5")

            base = 0.5 + (0.15 if is_etf else 0)
            # Deterministic tiebreaker: hash of symbol for stable ranking
            tiebreaker = hash(code) % 100 / 10000  # ~0.00-0.01 range
            if regime in ("WEAK_BULL",) and chg > 1.0 and has_vol:
                signals.append({"source": "momentum", "strategy_name": "momentum", "symbol": code,
                    "name": str(r.get("name", code)), "code": code,
                    "direction": "BUY", "price": price,
                    "confidence": min(0.8, base + abs(chg)*0.05) * session_mult,
                    "reason": f"强势{chg:+.1f}%放量", "priority": PRIORITY["momentum"],
                    "score": chg * 0.5 + (0.3 if has_vol else 0) + tiebreaker})
            elif regime == "RANGING" and abs(chg) > 1.0:
                signals.append({"source": "momentum", "strategy_name": "momentum", "symbol": code,
                    "name": str(r.get("name", code)), "code": code,
                    "direction": "BUY" if chg > 0 else "SELL", "price": price,
                    "confidence": base * session_mult,
                    "reason": f"震荡{'突破' if chg>0 else '回落'}{chg:+.1f}%",
                    "priority": PRIORITY["momentum"],
                    "score": abs(chg) * 0.3 + tiebreaker})
            elif regime in ("WEAK_BEAR",) and chg > 2.5:
                signals.append({"source": "momentum", "strategy_name": "momentum", "symbol": code,
                    "name": str(r.get("name", code)), "code": code,
                    "direction": "SELL", "price": price,
                    "confidence": min(0.7, base) * session_mult,
                    "reason": f"熊市反弹{chg:+.1f}%减仓", "priority": PRIORITY["momentum"],
                    "score": chg * 0.3 + tiebreaker})

        signals.sort(key=lambda x: -x["score"])
        return signals[:8]

    # ================================================================
    # Layer 2: Anomaly signals (statistical outliers)
    # ================================================================

    @staticmethod
    def generate_anomaly(quotes) -> list[dict]:
        """Detect statistical anomalies in volume/price."""
        signals = []
        try:
            vol_95 = quotes["volume"].quantile(0.95) if len(quotes) > 20 else float("inf")
            for _, r in quotes.iterrows():
                code = str(r["code"]); chg = float(r["change_pct"])
                price = float(r["price"]); vol = float(r.get("volume", 0))
                if abs(chg) > 5 or (vol > 0 and vol > vol_95):
                    signals.append({"source": "anomaly", "strategy_name": "anomaly", "symbol": code,
                        "name": str(r.get("name", code)), "code": code,
                        "direction": "BUY" if chg > 0 else "SELL", "price": price,
                        "confidence": 0.35, "priority": PRIORITY["anomaly"],
                        "reason": f"⚠异常: {'放量' if vol>vol_95 else ''}{'急涨' if chg>5 else '急跌' if chg<-5 else ''}",
                        "score": abs(chg) * 0.05})
        except Exception:
            pass
        return signals[:3]

    # ================================================================
    # Layer 3: Chart math signals (pattern-based)
    # ================================================================

    @staticmethod
    def generate_chart_math(symbols: list[str], sc=None) -> list[dict]:
        """Generate pattern-based signals using historical daily data."""
        signals = []
        if not symbols:
            return signals
        try:
            from src.analysis.chart_math import ChartMathEngine
            from src.data.sources.sina_client import SinaClient
            engine = ChartMathEngine()
            if sc is None:
                sc = SinaClient(cache_enabled=True)
            for sym in symbols[:3]:
                try:
                    daily = sc.get_stock_daily(sym, (date.today()-timedelta(days=60)).strftime('%Y%m%d'), date.today().strftime('%Y%m%d'))
                    if daily is None or len(daily) < 20:
                        continue
                    closes = daily["close"].tolist()
                    result = engine.analyze(
                        highs=daily["high"].tolist() if "high" in daily.columns else closes,
                        lows=daily["low"].tolist() if "low" in daily.columns else closes,
                        closes=closes, volumes=daily.get("volume", None),
                        account_size="small")
                    for cs in result.get("signals", []):
                        signals.append({"source": "chart_math", "strategy_name": "chart_math", "symbol": sym,
                            "name": sym, "code": sym, "direction": cs["direction"],
                            "price": closes[-1], "confidence": cs["confidence"],
                            "priority": PRIORITY["chart_math"],
                            "reason": f"📐{cs['pattern']}: {cs['reason']}",
                            "score": cs["confidence"] * 0.7})
                except Exception:
                    continue
        except Exception:
            pass
        return signals

    # ================================================================
    # Layer 4: AI advantage signals (forming patterns, predictions)
    # ================================================================

    @staticmethod
    def generate_ai_advantage(symbols: list[str], sc=None) -> list[dict]:
        """Detect forming patterns and breakout predictions."""
        signals = []
        try:
            from src.analysis.ai_advantage import EarlyPatternDetector, PredictiveScorer
            from src.data.sources.sina_client import SinaClient
            if sc is None:
                sc = SinaClient(cache_enabled=True)
            for sym in symbols[:3]:
                try:
                    daily = sc.get_stock_daily(sym, (date.today()-timedelta(days=60)).strftime('%Y%m%d'), date.today().strftime('%Y%m%d'))
                    if daily is None or len(daily) < 20:
                        continue
                    closes = daily["close"].tolist()
                    volumes = daily["volume"].tolist() if "volume" in daily.columns else None

                    # Forming pattern detection
                    forming = EarlyPatternDetector.forming_w_bottom(closes, volumes)
                    if forming and forming["confidence"] > 0.4:
                        signals.append({"source": "ai_forming", "strategy_name": "ai_forming", "symbol": sym,
                            "name": sym, "code": sym, "direction": "BUY",
                            "price": closes[-1], "confidence": forming["confidence"],
                            "priority": PRIORITY["ai_forming"],
                            "reason": f"📐{forming['pattern']}({forming['formation_pct']:.0f}%) {forming['action']}",
                            "score": forming["confidence"] * 0.6})

                    # Breakout prediction
                    pred = PredictiveScorer.breakout_probability(closes, volumes)
                    if pred["imminent"] and abs(pred["up_prob"] - 0.5) > 0.15:
                        direction = "BUY" if pred["up_prob"] > 0.5 else "SELL"
                        signals.append({"source": "ai_forming", "strategy_name": "ai_forming", "symbol": sym,
                            "name": sym, "code": sym, "direction": direction,
                            "price": closes[-1],
                            "confidence": abs(pred["up_prob"] - 0.5) * 2,
                            "priority": PRIORITY["ai_forming"],
                            "reason": f"📊突破临近(压缩{pred['compression']:.0%}) {pred['bias']}",
                            "score": abs(pred["up_prob"] - 0.5) * 1.5})
                except Exception:
                    continue
        except Exception:
            pass
        return signals

    # ================================================================
    # Unified Filter Pipeline (FIXED ORDER — no conflicts)
    # ================================================================

    def filter(self, signals: list[dict], context: dict = None) -> list[dict]:
        """Apply all filters in fixed order. No modifier can undo another."""
        if not signals:
            return []

        # Step 1: Position limit (hard reject)
        signals = self._filter_position_limit(signals, context)

        # Step 2: Deduplicate by symbol (keep highest score per symbol)
        seen = {}
        for s in signals:
            sym = s.get("symbol", "")
            if sym not in seen or s.get("score", 0) > seen[sym].get("score", 0):
                seen[sym] = s
        signals = list(seen.values())

        # Step 3: History adjustment
        signals = self._filter_history(signals, context)

        # Step 4: Crowding penalty
        signals = self._filter_crowding(signals)

        # Step 5: Wisdom boost
        signals = self._filter_wisdom(signals, context)

        # Step 6: Confidence cap
        for s in signals:
            s["confidence"] = min(0.90, max(0.05, s.get("confidence", 0.5)))

        # Step 7: Final sort by score × priority
        signals.sort(key=lambda x: -(x.get("score", 0) * x.get("priority", 1.0)))
        return signals

    def _filter_position_limit(self, signals, context):
        if not context:
            return signals
        try:
            import time
            # Cache held positions for 30 seconds to avoid repeated DB calls
            if self._held_cache is None or time.time() - self._held_cache_time > 30:
                from src.simulation.portfolio import PaperPortfolio
                with PaperPortfolio(name="main_paper") as pf:
                    self._held_cache = {
                        p.symbol: (p.market_value or 0) / (pf.total_value or 1)
                        for p in pf.get_active_positions()
                    }
                self._held_cache_time = time.time()
            return [s for s in signals if self._held_cache.get(s.get("symbol", ""), 0) <= 0.20]
        except Exception:
            return signals

    def _filter_history(self, signals, context):
        if not context:
            return signals
        outcomes = context.get("recent_outcomes", {})
        for s in signals:
            sym = s.get("symbol", "")
            if sym in outcomes:
                pnl = outcomes[sym].get("avg_pnl_pct", 0)
                if pnl < -2:
                    s["confidence"] = max(0.1, s.get("confidence", 0.5) - 0.3)
                    s["reason"] = s.get("reason", "") + f" [亏{pnl:.0f}%]"
                elif pnl > 2:
                    s["confidence"] = min(0.85, s.get("confidence", 0.5) + 0.1)
        return signals

    def _filter_crowding(self, signals):
        try:
            from src.agent.advanced_framework import CrowdingMonitor
            cw = CrowdingMonitor.check_crowding(signals, [])
            raw = cw.get("crowded_symbols", [])
            # Handle both [(sym, cnt), ...] and [sym, ...] formats
            crowded = {item[0] if isinstance(item, tuple) else item for item in raw}
            for s in signals:
                if s.get("symbol") in crowded:
                    s["confidence"] = min(s.get("confidence", 0.5), 0.35)
                    s["reason"] = s.get("reason", "") + " [拥挤]"
        except Exception as e:
            logger.warning(f"Crowding filter skipped: {e}")
        return signals

    def _filter_wisdom(self, signals, context):
        if not context:
            return signals
        wisdom = " ".join(context.get("wisdom", []))
        if not wisdom:
            return signals
        for s in signals:
            sym = s.get("symbol", "")
            # 修 08-21: 原对中文无空格文本 .split() 几乎永不产生交集。
            # 改为按股票代码匹配——wisdom 叙事点名该股时才有指导意义。
            if sym and sym in wisdom:
                s["confidence"] = min(0.85, s.get("confidence", 0.5) + 0.03)
        return signals
