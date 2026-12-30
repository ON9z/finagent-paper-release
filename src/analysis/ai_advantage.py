"""AI Advantage Engine — What humans CANNOT do.

1. Early Pattern Detection: spot forming patterns before completion
2. Cross-Stock Correlation: find leading/lagging relationships
3. Anomaly Detection: statistical outliers in volume/price
4. Multi-Timeframe Fusion: agreement across timeframes = conviction
5. Predictive Scoring: probability of breakout direction
"""

import math
from typing import Optional


class EarlyPatternDetector:
    """Detect patterns WHILE they're forming, not after completion.
    Human: "That's a W-bottom" (after it's done)
    AI: "This is 60% likely to become a W-bottom" (while forming)"""

    @staticmethod
    def forming_w_bottom(prices: list[float], volumes: list[float] = None) -> Optional[dict]:
        """Detect a W-bottom that's 60-80% formed.
        Returns probability and expected completion."""
        n = len(prices)
        if n < 15:
            return None

        # Find recent swing lows
        lows = []
        for i in range(2, n - 2):
            if prices[i] <= prices[i-1] and prices[i] <= prices[i-2] and \
               prices[i] <= prices[i+1] and prices[i] <= prices[i+2]:
                lows.append({"idx": i, "price": prices[i]})

        if len(lows) < 2:
            return None

        # Last two lows
        low1 = lows[-2]
        low2 = lows[-1]
        dist = low2["idx"] - low1["idx"]

        if dist < 3 or dist > 20:
            return None

        # Find peak between them
        between = prices[low1["idx"]:low2["idx"]]
        if not between:
            return None
        peak = max(between)

        # Check if forming: is price now rising from low2 toward neckline?
        recent = prices[low2["idx"]:]
        if len(recent) < 3:
            return None

        rising = recent[-1] > recent[0]
        progress = (recent[-1] - low2["price"]) / (peak - low2["price"]) if peak > low2["price"] else 0

        # Volume confirmation: lower volume at low2 = stronger signal
        vol_confirm = False
        if volumes and len(volumes) > low2["idx"]:
            vol1 = sum(volumes[max(0,low1["idx"]-2):low1["idx"]+2]) / 5
            vol2 = sum(volumes[max(0,low2["idx"]-2):low2["idx"]+2]) / 5
            vol_confirm = vol2 < vol1 * 0.8

        if not rising:
            return None

        formation_pct = min(95, progress * 100)
        confidence = min(0.85, 0.3 + formation_pct/200 + (0.15 if vol_confirm else 0))

        return {
            "pattern": "W底(形成中)",
            "formation_pct": round(formation_pct, 0),
            "neckline": round(peak, 2),
            "target": round(peak + (peak - min(low1["price"], low2["price"])), 2),
            "confidence": round(confidence, 2),
            "volume_confirm": vol_confirm,
            "action": "准备突破颈线时买入" if formation_pct > 70 else "观察等待",
        }


class CrossCorrelation:
    """Find leading/lagging relationships between stocks.
    Human: "These two stocks seem related"
    AI: "Stock A leads Stock B by exactly 3 minutes with r=0.87" """

    @staticmethod
    def find_leader(prices_a: list[float], prices_b: list[float],
                   max_lag: int = 10) -> dict:
        """Determine if A leads B or B leads A."""
        n = min(len(prices_a), len(prices_b))
        if n < 20:
            return {"leader": None, "correlation": 0}

        returns_a = [(prices_a[i] - prices_a[i-1]) / max(prices_a[i-1], 0.01)
                    for i in range(1, n)]
        returns_b = [(prices_b[i] - prices_b[i-1]) / max(prices_b[i-1], 0.01)
                    for i in range(1, n)]

        best_corr = 0
        best_lag = 0
        best_direction = "none"

        for lag in range(1, min(max_lag, n//3)):
            if lag < len(returns_a) and lag < len(returns_b):
                m = min(len(returns_a)-lag, len(returns_b)-lag)
                if m < 5:
                    continue
                # A leads B: proper Pearson correlation (A(t) × B(t+lag))
                a_slice = returns_a[:m]
                b_slice = returns_b[lag:lag+m]
                corr_ab = _pearson_r(a_slice, b_slice)

                if abs(corr_ab) > abs(best_corr):
                    best_corr = corr_ab
                    best_lag = lag
                    best_direction = "A→B" if corr_ab > 0 else "A→B(负相关)"

                # B leads A
                b_slice2 = returns_b[:m]
                a_slice2 = returns_a[lag:lag+m]
                corr_ba = _pearson_r(b_slice2, a_slice2)

                if abs(corr_ba) > abs(best_corr):
                    best_corr = corr_ba
                    best_lag = lag
                    best_direction = "B→A" if corr_ba > 0 else "B→A(负相关)"

        return {
            "leader": best_direction,
            "lag": best_lag,
            "correlation": round(best_corr, 3),
            "significant": abs(best_corr) > 0.5,
        }


class AnomalyDetector:
    """Statistical outlier detection.
    Human: "Volume seems high today"
    AI: "Volume is 3.2σ above 20-day mean → anomaly detected" """

    @staticmethod
    def detect(data: list[float], window: int = 20) -> dict:
        """Find anomalies using rolling z-score."""
        n = len(data)
        if n < window:
            return {"anomalies": [], "latest_zscore": 0}

        recent = data[-window:]
        mean = sum(recent) / window
        variance = sum((x - mean)**2 for x in recent) / window
        std = math.sqrt(variance) if variance > 0 else 1

        latest = data[-1]
        zscore = (latest - mean) / std if std > 0 else 0

        anomalies = []
        for i in range(window, n):
            window_data = data[i-window:i]
            w_mean = sum(window_data) / window
            w_var = sum((x - w_mean)**2 for x in window_data) / window
            w_std = math.sqrt(w_var) if w_var > 0 else 1
            z = (data[i] - w_mean) / w_std if w_std > 0 else 0
            if abs(z) > 2.5:
                anomalies.append({"idx": i, "value": data[i], "zscore": round(z, 1)})

        return {
            "anomalies": anomalies[-5:],
            "latest_zscore": round(zscore, 1),
            "is_anomaly": abs(zscore) > 2.5,
            "direction": "spike_up" if zscore > 2.5 else "spike_down" if zscore < -2.5 else "normal",
        }


class MultiTimeframeFusion:
    """Fuse signals across timeframes. Only act when multiple agree.
    Human: "Looks bullish on daily, but..."
    AI: "5min=BUY(0.7) + 30min=BUY(0.6) + Daily=BUY(0.8) = CONVICTION 0.82" """

    @staticmethod
    def fuse(signals_by_timeframe: dict) -> dict:
        """Fuse signals from multiple timeframes.
        Args: {"5min": signals, "30min": signals, "daily": signals}
        Returns: fused signals with conviction scores."""
        if not signals_by_timeframe:
            return {"signals": [], "conviction": 0}

        # Count agreement
        buy_count = 0
        sell_count = 0
        total_confidence = 0
        n_tf = len(signals_by_timeframe)

        for tf, signals in signals_by_timeframe.items():
            for s in signals:
                if s.get("direction") == "BUY":
                    buy_count += 1
                    total_confidence += s.get("confidence", 0.5)
                elif s.get("direction") == "SELL":
                    sell_count += 1

        # Fusion formula: agreement × confidence
        max_dir = max(buy_count, sell_count)
        agreement = max_dir / max(1, buy_count + sell_count)
        avg_conf = total_confidence / max(1, max_dir)
        conviction = agreement * avg_conf

        # Only act on high conviction
        fused_signals = []
        if conviction > 0.5:
            direction = "BUY" if buy_count >= sell_count else "SELL"
            fused_signals.append({
                "direction": direction,
                "conviction": round(conviction, 2),
                "timeframes_agreeing": f"{max_dir}/{n_tf}",
                "reason": f"多周期共振: {buy_count}买/{sell_count}卖 置信度{conviction:.0%}",
            })

        return {
            "signals": fused_signals,
            "conviction": round(conviction, 2),
            "agreement": round(agreement, 2),
            "is_strong": conviction > 0.7,
        }


class PredictiveScorer:
    """Predict breakout direction probability.
    Not just "is this a pattern?" but "where does it go next?" """

    @staticmethod
    def breakout_probability(prices: list[float], volumes: list[float] = None) -> dict:
        """Estimate probability of upward vs downward breakout."""
        n = len(prices)
        if n < 10:
            return {"up_prob": 0.5, "down_prob": 0.5}

        # Recent momentum
        recent = prices[-5:]
        momentum = (recent[-1] - recent[0]) / recent[0] if recent[0] > 0 else 0

        # Volatility compression (Bollinger squeeze → breakout imminent)
        std_recent = (sum((x - sum(recent)/len(recent))**2 for x in recent) / len(recent))**0.5
        std_all = (sum((x - sum(prices)/n)**2 for x in prices) / n)**0.5
        compression = std_recent / std_all if std_all > 0 else 1

        # Volume trend
        vol_trend = 0
        if volumes and len(volumes) >= 10:
            vol_recent = sum(volumes[-5:]) / 5
            vol_all = sum(volumes[-10:]) / 10
            vol_trend = (vol_recent / vol_all - 1) if vol_all > 0 else 0

        # Probability model
        up_prob = 0.5
        up_prob += momentum * 5         # Recent momentum
        up_prob += (1 - compression) * 0.2  # Compression = breakout soon
        up_prob += vol_trend * 0.3      # Rising volume on up-move = bullish

        up_prob = max(0.1, min(0.9, up_prob))

        return {
            "up_prob": round(up_prob, 2),
            "down_prob": round(1 - up_prob, 2),
            "momentum": round(momentum, 4),
            "compression": round(compression, 2),
            "vol_trend": round(vol_trend, 3),
            "imminent": compression < 0.6,  # Squeeze = breakout coming
            "bias": "看多" if up_prob > 0.6 else "看空" if up_prob < 0.4 else "中性",
        }


def _pearson_r(x: list[float], y: list[float]) -> float:
    """Pearson correlation coefficient. Returns 0 on degenerate input."""
    n = len(x)
    if n < 2 or len(y) != n:
        return 0.0
    mx = sum(x) / n
    my = sum(y) / n
    sx = sum((v - mx) ** 2 for v in x)
    sy = sum((v - my) ** 2 for v in y)
    if sx <= 0 or sy <= 0:
        return 0.0
    return sum((x[i] - mx) * (y[i] - my) for i in range(n)) / math.sqrt(sx * sy)
