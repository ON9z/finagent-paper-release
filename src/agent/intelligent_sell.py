"""Intelligent Sell Decision Matrix — replaces mechanical dead-money rules.

Three dimensions:
1. Market Temperature (regime-based dynamic thresholds)
2. Model Confidence (ML prediction score)
3. Relative Strength (stock vs index performance)

Decision matrix:
| Condition                           | Action                          |
|-------------------------------------|---------------------------------|
| BULL + Model BULLISH                | IGNORE 5-day rule, hold         |
| BEAR + Underperforming              | SELL early (don't wait)         |
| RANGING + Model NEUTRAL + <2%       | Execute 5-day sell              |
| ANY + Model BEARISH (conf < 45%)    | SELL immediately (logic stop)   |
"""

from datetime import date
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class IntelligentSellDecider:
    """Decide whether to sell based on market + model + relative strength."""

    def __init__(self):
        self._index_cache = {}

    def get_market_temperature(self) -> str:
        """P1: Use ADX trend strength instead of simple moving average.
        ADX > 25 = strong trend, < 20 = ranging, 20-25 = transition.
        Avoids the 2-3 day lag of MA crossovers."""
        try:
            from src.data.sources.sina_client import SinaClient
            import pandas as pd
            sc = SinaClient(cache_enabled=True)
            # Get recent daily data for index
            idx = sc.get_stock_daily("000001",
                (__import__('datetime').date.today() - __import__('datetime').timedelta(days=30)).strftime("%Y%m%d"),
                __import__('datetime').date.today().strftime("%Y%m%d"))
            if idx is not None and len(idx) >= 14:
                closes = idx["close"].values
                highs = idx["high"].values if "high" in idx.columns else closes
                lows = idx["low"].values if "low" in idx.columns else closes
                # ADX calculation
                tr = [max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1]))
                      for i in range(1, len(closes))]
                atr = pd.Series(tr).rolling(14).mean().iloc[-1] if len(tr)>=14 else 1
                # Guard against NaN ATR (can happen with insufficient data or flat prices)
                if pd.isna(atr) or atr <= 0:
                    atr = 1.0
                dm_plus = [max(highs[i]-highs[i-1], 0) if highs[i]-highs[i-1] > lows[i-1]-lows[i] else 0
                          for i in range(1, len(highs))]
                dm_minus = [max(lows[i-1]-lows[i], 0) if lows[i-1]-lows[i] > highs[i]-highs[i-1] else 0
                           for i in range(1, len(lows))]
                di_plus = pd.Series(dm_plus).rolling(14).mean().iloc[-1] / max(atr, 0.01) * 100
                di_minus = pd.Series(dm_minus).rolling(14).mean().iloc[-1] / max(atr, 0.01) * 100
                # Compute DX series across all periods, then smooth to get true ADX
                di_plus_s = pd.Series(dm_plus).rolling(14).mean() / max(atr, 0.01) * 100
                di_minus_s = pd.Series(dm_minus).rolling(14).mean() / max(atr, 0.01) * 100
                dx_s = abs(di_plus_s - di_minus_s) / (di_plus_s + di_minus_s + 0.01) * 100
                adx = dx_s.rolling(14).mean().iloc[-1]  # True ADX: smoothed DX
                if pd.isna(adx):
                    adx = 20

                if adx > 25:
                    return "BULL" if di_plus > di_minus else "BEAR"
                elif adx < 20:
                    return "RANGING"
                else:
                    return "TRANSITION"
        except Exception:
            pass
        return "RANGING"

    def get_model_confidence(self, symbol: str) -> Optional[float]:
        """Get ML model's short-term direction confidence for a stock.
        Returns 0-1 probability, or None if model unavailable."""
        try:
            from src.ml.predictor import MLPredictor
            import pandas as pd
            # Use minute model for quick assessment
            # 注(2026-08-29): 分钟模型已下线(MLPredictor.MINUTE_MODEL_ENABLED=False,
            # 零edge「永远猜跌」退化分类器), 故此处恒 return None, Rule1 逻辑止损不再触发。
            predictor = MLPredictor()
            if not predictor.minute_ready:
                return None
            # Try real minute data first, fall back to daily estimate
            try:
                from src.ml.minute_collector import MinuteBarCollector
                collector = MinuteBarCollector()
                df = collector.get_minute_data(symbol, days=3)
                if df is not None and len(df) >= 20:
                    prob = predictor.predict_minute(df)
                    if prob is not None:
                        return prob
            except Exception:
                pass
            # Fallback: skip prediction rather than feed garbage data
            return None
        except Exception:
            pass
        return None

    def get_relative_strength(self, symbols: list[str]) -> dict:
        """Compare each stock's return vs index return.
        Returns {symbol: relative_strength_pct}."""
        try:
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
            idx = sc.get_index_quotes(["000001"])
            idx_chg = float(idx.iloc[0]["change_pct"]) if idx is not None and len(idx) > 0 else 0

            quotes = sc.get_stock_quotes(symbols)
            result = {}
            if quotes is not None:
                for _, r in quotes.iterrows():
                    code = str(r["code"])
                    stock_chg = float(r["change_pct"])
                    result[code] = stock_chg - idx_chg  # Relative strength
            return result
        except Exception:
            return {}

    def should_sell(self, symbol: str, holding_days: int, gain_pct: float,
                    portfolio_name: str = "main_paper",
                    session: str = "normal_trading",
                    rel_strength_map: Optional[dict] = None,
                    market_temp: Optional[str] = None) -> dict:
        """Intelligent sell decision based on market + model + relative strength.

        Args:
            symbol: Stock code
            holding_days: Days held
            gain_pct: Current unrealized P&L percentage
            portfolio_name: Which portfolio
            rel_strength_map: ⭐ 可选的【本 tick 已批量取好】的相对强弱字典 {symbol: pct}。
                ⚠ 传 None（默认）⇒ **回退到「自己按单股取」= 与改前逐字节一致**
                ⇒ 其它调用点不受影响（见总账 W8/W16：调用方 `trading_daemon._execute_trading_cycle`
                改为每 tick 批量取一次，避免 2×M 次无界出网）。
            market_temp: ⭐ 可选的本 tick 市场温度。传 None（默认）⇒ 回退到自己取。

        Returns:
            {sell: bool, reason: str, urgency: str}
        """
        is_small = "main_paper" in portfolio_name
        temperature = self.get_market_temperature() if market_temp is None else market_temp
        confidence = self.get_model_confidence(symbol)
        if rel_strength_map is None:
            rel_strength = self.get_relative_strength([symbol]).get(symbol, 0)
        else:
            rel_strength = rel_strength_map.get(symbol, 0)

        # === Decision Matrix ===

        # Rule 1: Model bearish → immediate sell (logic stop)
        if confidence is not None and confidence < 0.45:
            if session == "opening_volatile":
                # 开盘波动期(前30min)分钟模型数据不足(当日几乎无盘中数据), 看空置信度不可靠。
                # 08-27 实锤: 鳄鱼 09:30 因 conf=38% 误卖 300327 在当日最低点(23.25),
                # 全天反弹 +3.55%。机械止损(_check_stop_loss_portfolio_sqlite)仍兜底真实下跌,
                # 此处仅暂缓「模型止损」, 待开盘波动平息后下一 cycle 再判。
                return {"sell": False,
                        "reason": f"🌅开盘波动期暂缓模型止损(conf={confidence:.0%},分钟数据不足)",
                        "urgency": "none"}
            return {"sell": True, "reason": f"🤖模型看空({confidence:.0%})→逻辑止损", "urgency": "high"}

        # Rule 2: BULL market → relaxed rules
        if temperature == "BULL":
            if confidence is not None and confidence > 0.65:
                # Model bullish in bull market → IGNORE time rule
                if gain_pct > -2:  # Only hold if not losing significantly
                    return {"sell": False, "reason": f"🔥牛市+模型看多({confidence:.0%})→持有",
                            "urgency": "none"}
                else:
                    # CRITICAL FIX: losing position with high model confidence — still must protect capital
                    return {"sell": True,
                            "reason": f"🔥牛市+模型看多但亏损{gain_pct:+.1f}%超阈值→风控止损",
                            "urgency": "high"}
            # Bull market extended hold: 15 days + <0%
            if holding_days > 15 and gain_pct < 0:
                return {"sell": True, "reason": f"🔥牛市持{holding_days}d仍亏→换仓", "urgency": "low"}

        # Rule 3: BEAR market → tightened rules
        if temperature == "BEAR":
            if rel_strength < -2:  # Underperforming index by >2%
                return {"sell": True, "reason": f"❄️弱势跑输大盘{rel_strength:+.1f}%→止损",
                        "urgency": "high"}
            # Bear market shortened: 3 days + <1%
            if holding_days > 3 and gain_pct < 1:
                return {"sell": True, "reason": f"❄️熊市持{holding_days}d仅{gain_pct:+.1f}%→保本",
                        "urgency": "medium"}

        # Rule 4: RANGING market → standard rules
        if temperature == "RANGING":
            if confidence is not None and confidence > 0.65:
                return {"sell": False, "reason": f"🌀模型看多({confidence:.0%})→暂持",
                        "urgency": "none"}
            dead_days = 5 if is_small else 20
            if holding_days > dead_days and gain_pct < 2:
                return {"sell": True, "reason": f"🌀震荡持{holding_days}d仅{gain_pct:+.1f}%→换仓",
                        "urgency": "medium"}

        # Rule 4b: TRANSITION market → defensive (tight stops, quick exits)
        if temperature == "TRANSITION":
            if gain_pct < -3:
                return {"sell": True, "reason": f"⚠转换期跌{gain_pct:+.1f}%→防御性止损",
                        "urgency": "high"}
            if holding_days > 3 and gain_pct > 1:
                return {"sell": True, "reason": f"⚠转换期持{holding_days}d赚{gain_pct:+.1f}%→落袋",
                        "urgency": "medium"}
            return {"sell": False, "reason": "⚠市场转换期→观望", "urgency": "none"}

        # Rule 5: Relative strength check (any market)
        if holding_days > 5 and rel_strength < -2:
            return {"sell": True, "reason": f"📉持续跑输大盘{rel_strength:+.1f}%→止损",
                    "urgency": "medium"}

        # Default: hold
        return {"sell": False, "reason": f"持有观察(市场:{temperature})", "urgency": "none"}

    def break_even_recovery(self, symbol: str, holding_days: int,
                              gain_pct: float, portfolio_name: str = "main_paper",
                              vs_market_pct: float = 0, volume_ratio: float = 1.0,
                              broke_high: bool = False) -> dict:
        """Handle the 'finally back to profit after being trapped' scenario.

        Key principle: past cost is irrelevant. Only current risk/reward matters.

        Returns {action, reason, adjust_stop_loss, adjust_take_profit, ...}
        """
        is_small = "main_paper" in portfolio_name
        just_breakeven = -1 < gain_pct < 3  # Held long time, just turned green

        # === Step 1: Opportunity cost audit ===
        beat_market = vs_market_pct > 3      # Beat index by >3%
        trailing_weak = vs_market_pct < -3    # Lagged index by >3%
        volume_surge = volume_ratio > 1.5     # Significant volume increase

        # === Decision Matrix ===

        # Q1: Beat the market?
        if trailing_weak:
            # Scenario A: Weak rebound — exit immediately
            return {
                "action": "SELL_ALL",
                "reason": f"弱势反弹: 跑输大盘{vs_market_pct:+.1f}% → 趁活着出来,果断离场",
                "urgency": "high",
            }

        # Beat the market → Q2
        if beat_market:
            if volume_surge and broke_high:
                # Scenario: Strong breakout — add position (explorer) or hold (validator)
                if is_small:
                    return {
                        "action": "ADD_20PCT",
                        "reason": "放量突破前高→主力洗盘确认,追加20%仓位博超额",
                        "adjust_stop_loss": 0.02,  # Tighten stop
                        "urgency": "high",
                    }
                else:
                    return {
                        "action": "HOLD",
                        "reason": "放量突破前高→验证者持仓不动,止损上移至成本价",
                        "adjust_stop_loss_to_cost": True,
                        "urgency": "low",
                    }
            else:
                # Beat market but no breakout → hold with trailing stop
                return {
                    "action": "HOLD_TRAILING",
                    "reason": f"逆势走强{vs_market_pct:+.1f}%→移动止盈至成本价,博取独立逻辑",
                    "adjust_stop_loss_to_cost": True,
                    "urgency": "medium",
                }

        # Q3: Held too long? (>5 days, minimal profit)
        if holding_days > 5 and gain_pct < 2:
            if is_small:
                return {
                    "action": "HOLD_3MORE_DAYS",
                    "reason": f"探索者持{holding_days}d仅{gain_pct:+.1f}%→再给3天,不涨即走",
                    "hard_exit_days": 3,
                    "urgency": "low",
                }
            else:
                return {
                    "action": "SELL_ALL",
                    "reason": f"验证者死资金: 持{holding_days}d>{5}d且盈利<2%→清仓换仓",
                    "urgency": "medium",
                }

        # Default: just turned green, give it 2 more days
        if just_breakeven:
            return {
                "action": "HOLD_2MORE_DAYS",
                "reason": f"刚解套持{holding_days}d→保本止损,再给2天博超额",
                "adjust_stop_loss_to_breakeven": True,
                "urgency": "low",
            }

        return {
            "action": "HOLD",
            "reason": f"持{holding_days}d盈{gain_pct:+.1f}%→观望",
            "urgency": "none",
        }

    def get_summary(self) -> dict:
        """Get a quick summary for display."""
        temp = self.get_market_temperature()
        return {
            "temperature": temp,
            "advice": {
                "BULL": "放宽持仓时间，给盈利空间",
                "BEAR": "收紧持仓时间，微利即安",
                "RANGING": "标准规则执行"
            }.get(temp, "标准执行"),
        }
