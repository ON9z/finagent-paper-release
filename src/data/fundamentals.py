"""Fundamental data fetcher — ROE, revenue, margin, debt via AKShare.

AKShare function used: ak.stock_financial_abstract_ths(symbol, indicator="按报告期")
Returns historical quarterly reports with: 净利润, 净利润同比增长率, 营业总收入,
营业总收入同比增长率, 基本每股收益, 每股净资产, ROE, 毛利率, 资产负债率.

Usage:
    from src.data.fundamentals import FundamentalFetcher
    ff = FundamentalFetcher()
    f = ff.get_fundamentals("600519")
    # {"roe": 30.5, "revenue_growth": 15.2, "gross_margin": 91.8, "debt_ratio": 21.3, "score": 0.85}
"""

import json, time, threading
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from src.utils.logging_config import get_logger
from src.utils.cache import get_cache

logger = get_logger(__name__)

CACHE_TTL = 86400  # 24 hours — fundamentals don't change intraday


class FundamentalFetcher:
    """Fetch and score fundamental data for stocks."""

    def __init__(self):
        self._cache = get_cache()
        self._lock = threading.Lock()

    def get_fundamentals(self, symbol: str, force: bool = False) -> Optional[dict]:
        """Get latest fundamental metrics for a stock. Returns dict or None."""
        cache_key = f"fundamentals_{symbol}"
        if not force:
            cached = self._cache.get(cache_key)
            if cached:
                return cached

        try:
            import akshare as ak
            df = ak.stock_financial_abstract_ths(symbol=symbol, indicator="按报告期")
            if df is None or len(df) == 0:
                return None

            # Data is sorted oldest-first — get latest row
            latest = df.iloc[-1]
            # Parse Chinese-formatted values ("1.47亿" → 147000000, "23.38%" → 23.38)
            def _parse(val):
                if val is None or val == "" or val == "False":
                    return None
                s = str(val).strip()
                if s.endswith("亿"):
                    try: return float(s[:-1]) * 1e8
                    except: return None
                if s.endswith("万"):
                    try: return float(s[:-1]) * 1e4
                    except: return None
                if s.endswith("%"):
                    try: return float(s[:-1])
                    except: return None
                try: return float(s)
                except: return None

            net_profit_yoy = _parse(latest.get("净利润同比增长率"))
            revenue_yoy = _parse(latest.get("营业总收入同比增长率"))
            revenue = _parse(latest.get("营业总收入"))
            net_profit = _parse(latest.get("净利润"))
            eps = _parse(latest.get("基本每股收益"))
            bvps = _parse(latest.get("每股净资产"))
            roe = _parse(latest.get("净资产收益率"))
            gross_margin = _parse(latest.get("销售毛利率"))
            debt_ratio = _parse(latest.get("资产负债率"))

            # Calculate fundamental score (0-1)
            score = self._calculate_score(
                roe=roe, revenue_growth=revenue_yoy,
                gross_margin=gross_margin, debt_ratio=debt_ratio,
                net_profit_yoy=net_profit_yoy,
            )

            result = {
                "symbol": symbol,
                "report_date": str(latest.get("报告期", "")),
                "revenue": revenue,
                "revenue_growth": round(revenue_yoy, 1) if revenue_yoy is not None else None,
                "net_profit": net_profit,
                "net_profit_yoy": round(net_profit_yoy, 1) if net_profit_yoy is not None else None,
                "eps": round(eps, 2) if eps is not None else None,
                "bvps": round(bvps, 2) if bvps is not None else None,
                "roe": round(roe, 1) if roe is not None else None,
                "gross_margin": round(gross_margin, 1) if gross_margin is not None else None,
                "debt_ratio": round(debt_ratio, 1) if debt_ratio is not None else None,
                "score": round(score, 2),
                "fetched_at": datetime.now().isoformat(),
            }

            self._cache.set(cache_key, result, ttl=CACHE_TTL)
            return result

        except ImportError:
            logger.debug("AKShare not available for fundamentals")
            return None
        except Exception as e:
            logger.debug("Fundamentals fetch %s: %s", symbol, e)
            return None

    def _calculate_score(self, roe=None, revenue_growth=None,
                         gross_margin=None, debt_ratio=None,
                         net_profit_yoy=None) -> float:
        """Calculate composite fundamental score 0-1.

        Components (equal weight):
          - ROE > 15% → +0.25
          - Revenue growth > 10% → +0.25
          - Gross margin > 30% → +0.25
          - Debt ratio < 60% → +0.25
          - Penalty: net profit declining → -0.1
        """
        score = 0.0
        components = 0

        if roe is not None:
            components += 1
            # ROE from THS is already in % (e.g. 30.25 = 30.25%)
            if roe > 20:
                score += 1.0
            elif roe > 15:
                score += 0.8
            elif roe > 10:
                score += 0.5
            elif roe > 5:
                score += 0.2
            # <5% → 0

        if revenue_growth is not None:
            components += 1
            if revenue_growth > 20:
                score += 1.0
            elif revenue_growth > 10:
                score += 0.8
            elif revenue_growth > 5:
                score += 0.5
            elif revenue_growth > 0:
                score += 0.2

        if gross_margin is not None:
            components += 1
            if gross_margin > 50:
                score += 1.0
            elif gross_margin > 30:
                score += 0.8
            elif gross_margin > 20:
                score += 0.5
            elif gross_margin > 10:
                score += 0.2

        if debt_ratio is not None:
            components += 1
            if debt_ratio < 30:
                score += 1.0
            elif debt_ratio < 50:
                score += 0.8
            elif debt_ratio < 60:
                score += 0.5
            elif debt_ratio < 70:
                score += 0.2

        # Penalty: profit declining
        if net_profit_yoy is not None and net_profit_yoy < 0:
            score -= 0.3

        base = score / max(components, 1) if components > 0 else 0.5
        return max(0.0, min(1.0, base))

    @staticmethod
    def _safe_float(val) -> Optional[float]:
        """Safely convert to float, return None on failure."""
        if val is None or val == "" or val == "-":
            return None
        try:
            return float(val)
        except (ValueError, TypeError):
            return None

    def get_batch_fundamentals(self, symbols: list[str]) -> dict[str, dict]:
        """Fetch fundamentals for multiple stocks (sequential, to avoid rate limits)."""
        results = {}
        for sym in symbols:
            try:
                f = self.get_fundamentals(sym)
                if f:
                    results[sym] = f
            except Exception:
                pass
        return results


# Global singleton
_ff: Optional[FundamentalFetcher] = None
_ff_lock = threading.Lock()


def get_fundamental_fetcher() -> FundamentalFetcher:
    global _ff
    if _ff is None:
        with _ff_lock:
            if _ff is None:
                _ff = FundamentalFetcher()
    return _ff
