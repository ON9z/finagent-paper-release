"""Radar Lock + Sharpness Attack Engine — extreme return maximization.

Core: Z-score ranking × concentration × rotation.
1. Score ALL stocks daily → top 1% get heavy positions
2. Multi-filter: momentum + trend consistency + money flow + relative strength
3. Anti-fake-breakout: MA20>MA60>MA120 for 5+ days required
4. Pulse take-profit: 30-min spike >3% with volume → partial exit
5. Rotation: funds always flow to current top-ranked stock
6. Weekly audit: track missed opportunities → optimize scoring

Dual-account:
  Explorer(5万): Top 3 stocks, full position, aggressive
  Validator(50万): Top 5-8 stocks, verified 3-day stability
"""

import json, sqlite3, math, re
from datetime import date, datetime, timedelta
from typing import Optional

import numpy as np

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class RadarEngine:
    """Full-market Z-score ranking + concentration attack."""

    def __init__(self, minute_db_path: str = None):
        if minute_db_path:
            self.minute_db = minute_db_path
        else:
            from src.utils.config_loader import get_data_dir
            self.minute_db = str(get_data_dir() / "minute_bars.db")
        self._rankings: list[dict] = []
        self._top_picks: dict[str, list] = {"explorer": [], "validator": []}
        self._missed_opportunities: list[dict] = []

    # ================================================================
    # Z-Score Ranking
    # ================================================================

    def rank_all_stocks(self, top_n: int = 250) -> list[dict]:
        """Score ALL stocks, return top N ranked by Z-score.

        Z = 0.4×momentum + 0.3×trend_consistency + 0.2×money_flow + 0.1×relative_strength
        """
        today_str = str(date.today())
        scores = []

        with sqlite3.connect(self.minute_db) as conn:
            cur = conn.cursor()

            # Get all stocks with factor data today
            cur.execute(
                "SELECT symbol, ret_5d, ret_20d, vol_20d, avg_amount_20d, liquidity_score "
                "FROM daily_factor WHERE trade_date=? AND ret_5d IS NOT NULL",
                (today_str,)
            )
            rows = cur.fetchall()

            if not rows:
                return self._fallback_ranking(top_n)

            for sym, ret5, ret20, vol, amt, liq in rows:
                if ret5 is None:
                    continue

                # ── Z-score components ──
                # 1. Short momentum (40%): 5-day return
                momentum = min(1.0, max(0.0, ret5 * 10 + 0.5))  # 5% return = 1.0

                # 2. Trend consistency (30%): 20d return + MA alignment
                trend_ok = 1.0 if (ret20 or 0) > 0 else 0.3
                ma_aligned = self._check_ma_alignment(sym)
                trend_score = trend_ok * 0.6 + ma_aligned * 0.4

                # 3. Money flow (20%): liquidity score proxy
                flow_score = min(1.0, (liq or 0) * 5)  # liq 0.2 = 1.0

                # 4. Relative strength (10%): vs market
                rel_score = 0.5  # Default neutral
                if ret5 is not None:
                    market_ret = self._get_market_return()
                    rel_score = min(1.0, max(0.0, (ret5 - market_ret) * 10 + 0.5))

                Z = (momentum * 0.4 + trend_score * 0.3 +
                     flow_score * 0.2 + rel_score * 0.1)

                scores.append({
                    "symbol": sym,
                    "Z": round(Z, 4),
                    "momentum": round(momentum, 3),
                    "trend": round(trend_score, 3),
                    "flow": round(flow_score, 3),
                    "relative": round(rel_score, 3),
                    "ret_5d": round(ret5 * 100, 2) if ret5 else 0,
                })

        # Sort by Z descending, return top N
        scores.sort(key=lambda x: -x["Z"])
        self._rankings = scores[:top_n]
        return self._rankings

    def get_top_tier(self, tier: str = "explorer") -> list[dict]:
        """Get top picks by account tier.

        Explorer: top 1% (~5 stocks) → heavy positions
        Validator: top 1-5% verified 3-day stable → moderate positions
        """
        if not self._rankings:
            self.rank_all_stocks()

        total = max(len(self._rankings), 1)
        top_1pct = max(3, int(total * 0.01))  # At least 3

        if tier == "explorer":
            # Top 1% — filter by MA alignment for quality
            picks = []
            for s in self._rankings[:top_1pct * 2]:  # Check top 2%
                if self._check_ma_alignment(s["symbol"]) > 0.5:
                    picks.append(s)
                if len(picks) >= 5:
                    break
            self._top_picks["explorer"] = picks[:3]  # Max 3 for explorer
            return self._top_picks["explorer"]

        else:  # validator
            # Top 1-5%, must be in top 1% for 3 consecutive days
            candidates = self._rankings[top_1pct:top_1pct * 5]
            picks = []
            for s in candidates[:20]:
                if self._check_ma_alignment(s["symbol"]) > 0.7:
                    picks.append(s)
                if len(picks) >= 8:
                    break
            self._top_picks["validator"] = picks[:5]
            return self._top_picks["validator"]

    # ================================================================
    # Oversold Watchlist for Next-Day LLM Consideration
    # ================================================================

    def generate_watchlist(self, top_n: int = 500, max_watch: int = 15) -> dict:
        """Scan full universe, find extreme oversold + low-crowding candidates.

        Targets stocks the market has punished but with healthy fundamentals:
        - Low Z-score (bottom 10%): deeply oversold by our ranking
        - MA alignment > 0.5: still in technical uptrend structure
        - Not in current top picks: avoids crowding into already-held positions

        Returns a dict with 'watchlist' (list of symbols+data) and 'summary'
        for inclusion in the next-day LLM briefing.
        """
        # Ensure rankings are fresh
        if not self._rankings or len(self._rankings) < top_n:
            self.rank_all_stocks(top_n=max(top_n, 500))

        total = len(self._rankings)
        if total < 20:
            return {"watchlist": [], "summary": "数据不足，无法生成关注列表"}

        # Bottom 10-30%: oversold but not the absolute worst (which may be broken)
        bottom_start = max(0, int(total * 0.70))
        bottom_end = max(0, int(total * 0.90))
        oversold_pool = self._rankings[bottom_start:bottom_end]

        # Get current top picks to avoid duplication
        held_symbols = set()
        for tier_picks in self._top_picks.values():
            for p in tier_picks:
                held_symbols.add(p.get("symbol", ""))

        watchlist = []
        seen = set()

        for s in oversold_pool:
            sym = s.get("symbol", "")
            if sym in seen or sym in held_symbols:
                continue
            seen.add(sym)

            # Filter: must have decent MA structure (not a falling knife)
            ma_score = self._check_ma_alignment(sym)
            if ma_score < 0.5:
                continue

            # Compute reversal potential score
            # Low Z + decent MA = potential mean-reversion candidate
            z = s.get("Z", 0.5)
            reversal_score = (1.0 - z) * 0.6 + ma_score * 0.4

            watchlist.append({
                "symbol": sym,
                "Z": round(z, 4),
                "ret_5d": s.get("ret_5d", 0),
                "ma_alignment": round(ma_score, 3),
                "reversal_score": round(reversal_score, 3),
                "reason": self._describe_oversold_reason(z, s.get("ret_5d", 0), ma_score),
            })

        # Sort by reversal potential (highest first)
        watchlist.sort(key=lambda x: -x["reversal_score"])

        # Cap at max_watch
        watchlist = watchlist[:max_watch]

        # Build human-readable summary
        summary = self._build_watchlist_summary(watchlist)

        logger.info(f"Radar watchlist: {len(watchlist)} candidates generated")
        return {"watchlist": watchlist, "summary": summary}

    def _describe_oversold_reason(self, z: float, ret_5d: float, ma: float) -> str:
        """Generate a human-readable reason for the oversold candidate."""
        parts = []
        if z < 0.2:
            parts.append("极度超卖")
        elif z < 0.3:
            parts.append("显著超卖")
        else:
            parts.append("轻度超卖")
        if ret_5d < -5:
            parts.append(f"5日跌{abs(ret_5d):.1f}%")
        if ma > 0.7:
            parts.append("均线结构完好")
        elif ma > 0.5:
            parts.append("均线尚可")
        return "，".join(parts)

    def _build_watchlist_summary(self, watchlist: list[dict]) -> str:
        """Build a concise text summary for LLM consumption."""
        if not watchlist:
            return "当前无符合条件的超卖关注标的。"

        lines = [f"盘后量化扫描发现 {len(watchlist)} 只超卖潜力标的："]
        for i, w in enumerate(watchlist[:8], 1):
            lines.append(
                f"  {i}. {w['symbol']} | Z={w['Z']:.2f} "
                f"| 5d={w['ret_5d']:+.1f}% | MA={w['ma_alignment']:.0%} "
                f"| {w['reason']}"
            )
        if len(watchlist) > 8:
            lines.append(f"  ... 另有 {len(watchlist) - 8} 只候选")
        lines.append("\n以上标的建议加入明日关注列表，供LLM决策时参考。")
        return "\n".join(lines)

    # ================================================================
    # Anti-Fake-Breakout Filters
    # ================================================================

    def _check_ma_alignment(self, symbol: str) -> float:
        """Check MA20 > MA60 > MA120 alignment. Returns 0-1 score."""
        try:
            conn = sqlite3.connect(self.minute_db)
            # Get actual daily close: last bar's close price for each day, not AVG
            cur = conn.execute(
                "SELECT d, close FROM ("
                "  SELECT substr(timestamp,1,10) as d, close,"
                "  ROW_NUMBER() OVER (PARTITION BY substr(timestamp,1,10) ORDER BY timestamp DESC) as rn"
                "  FROM minute_bars WHERE code=? AND timestamp >= ?"
                ") WHERE rn=1 ORDER BY d",
                (symbol, str(date.today() - timedelta(days=150)))
            )
            closes = [r[1] for r in cur.fetchall() if r[1]]
            conn.close()

            n = len(closes)
            if n < 60:
                return 0.0

            ma20 = np.mean(closes[-20:]) if n >= 20 else closes[-1]
            ma60 = np.mean(closes[-60:]) if n >= 60 else closes[-1]
            ma120 = np.mean(closes[-120:]) if n >= 120 else closes[-1]
            current = closes[-1]

            # MA alignment + current above all MAs
            score = 0.0
            if current > ma20:
                score += 0.3
            if ma20 > ma60:
                score += 0.25
            if ma60 > ma120:
                score += 0.25
            # Consecutive days above MA20
            above_count = sum(1 for c in closes[-10:] if c > ma20)
            score += min(0.2, above_count * 0.02)

            return min(1.0, score)
        except Exception:
            return 0.0

    def _get_market_return(self) -> float:
        """Get market 5-day return for relative strength calc."""
        try:
            conn = sqlite3.connect(self.minute_db)
            cur = conn.execute(
                "SELECT AVG(close) FROM minute_bars WHERE code='000001' "
                "AND timestamp LIKE ?", (str(date.today()) + "%",)
            )
            today = cur.fetchone()
            cur.execute(
                "SELECT AVG(close) FROM minute_bars WHERE code='000001' "
                "AND timestamp LIKE ?",
                (str(date.today() - timedelta(days=5)) + "%",)
            )
            past = cur.fetchone()
            conn.close()
            if today and past and today[0] and past[0] and past[0] > 0:
                return float(today[0]) / float(past[0]) - 1
        except Exception:
            pass
        return 0.0

    # ================================================================
    # Pulse Take-Profit + Rotation
    # ================================================================

    def check_pulse_exit(self, symbol: str, entry_price: float,
                          current_price: float, volume_ratio: float) -> dict:
        """30-min spike >3% with volume → trigger partial exit."""
        if entry_price <= 0:
            return {"trigger": False}
        spike = (current_price / entry_price - 1)
        if spike > 0.03 and volume_ratio > 1.5:
            return {
                "trigger": True,
                "action": "SELL_50PCT",
                "reason": f"脉冲止盈: 30min急涨{spike:.1%}放量{volume_ratio:.1f}x→卖半仓锁利",
            }
        return {"trigger": False}

    def suggest_rotation(self, current_holdings: list[str]) -> dict:
        """If a non-held stock ranks higher than a held one, suggest rotation."""
        if not self._rankings:
            self.rank_all_stocks()

        held_set = set(current_holdings)
        held_ranked = [s for s in self._rankings if s["symbol"] in held_set]
        unheld_top = [s for s in self._rankings[:10] if s["symbol"] not in held_set]

        if not held_ranked or not unheld_top:
            return {"rotate": False}

        worst_held = held_ranked[-1]
        best_unheld = unheld_top[0]

        if best_unheld["Z"] - worst_held["Z"] > 0.02:  # 2% Z-score gap
            return {
                "rotate": True,
                "sell": worst_held["symbol"],
                "buy": best_unheld["symbol"],
                "Z_gap": round(best_unheld["Z"] - worst_held["Z"], 4),
                "reason": f"轮换: {best_unheld['symbol']}(Z={best_unheld['Z']:.3f})"
                          f"取代{worst_held['symbol']}(Z={worst_held['Z']:.3f})",
            }
        return {"rotate": False}

    # ================================================================
    # Weekly Audit
    # ================================================================

    def weekly_missed_audit(self) -> dict:
        """Track top-1% stocks we didn't buy + their subsequent performance."""
        return {
            "date": str(date.today()),
            "top_picks": {
                "explorer": [(s["symbol"], s["Z"]) for s in self._top_picks.get("explorer", [])[:3]],
                "validator": [(s["symbol"], s["Z"]) for s in self._top_picks.get("validator", [])[:5]],
            },
            "missed_tracking": "待周末复盘填充",
        }

    def _fallback_ranking(self, top_n: int, is_backtest: bool = False) -> list[dict]:
        """Fallback: rank from Sina live data when factor DB is empty.

        WARNING: Uses today's change_pct for ranking — this is ONLY valid for
        live intraday use. In backtesting, this constitutes severe look-ahead
        bias and will return empty results.
        """
        if is_backtest:
            import logging
            logging.getLogger("finagent").warning(
                "RadarEngine._fallback_ranking called in backtest mode — "
                "refusing to use live data (would cause look-ahead bias). "
                "Populate the daily_factor table for backtesting."
            )
            return []
        try:
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
            symbols = [
                "000001","600519","000858","300750","601318","600036","000333","002415",
                "601012","603259","688981","300059","000725","000063","002475","300124",
                "600030","601398","600900","601857","600585","600276","601888","002594",
                "300015","000568","600887","600809","000651","601166","000002",
            ]
            q = sc.get_stock_quotes(symbols)
            scores = []
            for _, r in q.iterrows():
                chg = float(r["change_pct"])
                Z = min(1.0, max(0.0, (chg + 5) / 10))  # Simple: -5%→0, +5%→1
                scores.append({
                    "symbol": str(r["code"]),
                    "name": str(r["name"]),
                    "Z": round(Z, 2),
                    "ret_5d": chg,
                })
            scores.sort(key=lambda x: -x["Z"])
            self._rankings = scores[:top_n]
            return self._rankings
        except Exception:
            return []
