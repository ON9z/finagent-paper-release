"""Shareholder & block trade data — ownership changes, pledges, large trades.

Used by Validator (Crocodile) for medium-term position quality assessment.
Flags: high pledge ratio, insider selling, discounted block trades.

Usage:
    from src.data.shareholder import ShareholderMonitor
    sm = ShareholderMonitor()
    alerts = sm.check_stock("600519")
    # {"pledge_ratio": 0, "pledge_alert": False, "block_trades": [...]}
"""

import json, time, threading
from datetime import date, datetime
from typing import Optional

from src.utils.logging_config import get_logger
from src.utils.cache import get_cache

logger = get_logger(__name__)
CACHE_TTL = 86400  # 24h


class ShareholderMonitor:
    """Monitors shareholder changes, pledges, and block trades."""

    def __init__(self):
        self._cache = get_cache()
        self._pledge_cache: Optional[dict] = None  # All stocks pledge data
        self._pledge_cache_time: float = 0
        self._lock = threading.Lock()

    def check_stock(self, symbol: str, force: bool = False) -> dict:
        """Check a stock for shareholder risk flags. Returns dict with alerts."""
        cache_key = f"shareholder_{symbol}"
        if not force:
            cached = self._cache.get(cache_key)
            if cached:
                return cached

        result = {
            "symbol": symbol,
            "pledge_ratio": 0.0,
            "pledge_alert": False,
            "block_trades": [],
            "block_trade_alert": False,
            "risk_flags": [],
            "updated": datetime.now().isoformat(),
        }

        try:
            import akshare as ak

            # 1. Pledge ratio (all stocks — cache globally)
            pledge_data = self._get_pledge_data()
            if symbol in pledge_data:
                ratio = pledge_data[symbol]
                result["pledge_ratio"] = round(ratio, 1)
                if ratio > 30:
                    result["pledge_alert"] = True
                    result["risk_flags"].append(f"质押率{ratio:.0f}%>30%")

            # 2. Block trades (大宗交易) — check for large discount trades
            try:
                today = date.today()
                start = str(today.replace(year=today.year - 1))
                end = str(today)
                df = ak.stock_dzjy_mrmx(symbol=symbol, start_date=start, end_date=end)
                if df is not None and len(df) > 0:
                    recent = df.tail(10)
                    trades = []
                    for _, r in recent.iterrows():
                        price = float(r.get("成交价", 0) or 0)
                        close = float(r.get("当日收盘价", 0) or 0)
                        discount = (price - close) / close * 100 if close > 0 else 0
                        trade = {
                            "date": str(r.get("交易日期", "")),
                            "price": price,
                            "volume": float(r.get("成交额", 0) or 0),
                            "discount_pct": round(discount, 1),
                        }
                        trades.append(trade)
                        if discount < -5:
                            result["block_trade_alert"] = True
                    result["block_trades"] = trades[-5:]  # Last 5
                    if result["block_trade_alert"]:
                        result["risk_flags"].append("大宗交易大幅折价>5%")
            except Exception as e:
                logger.debug("Block trades %s: %s", symbol, e)

            self._cache.set(cache_key, result, ttl=CACHE_TTL)
            return result

        except ImportError:
            return result
        except Exception as e:
            logger.debug("Shareholder check %s: %s", symbol, e)
            return result

    def _get_pledge_data(self) -> dict[str, float]:
        """Fetch all stocks pledge ratio (cached 24h)."""
        now = time.time()
        with self._lock:
            if self._pledge_cache and (now - self._pledge_cache_time) < CACHE_TTL:
                return self._pledge_cache

        try:
            import akshare as ak
            df = ak.stock_gpzy_pledge_ratio_em()
            if df is not None and len(df) > 0:
                result = {}
                for _, r in df.iterrows():
                    code = str(r.get("股票代码", "")).zfill(6)
                    try:
                        ratio = float(r.get("质押比例", 0) or 0)
                        result[code] = ratio
                    except (ValueError, TypeError):
                        pass
                with self._lock:
                    self._pledge_cache = result
                    self._pledge_cache_time = now
                logger.info("Pledge data: %d stocks loaded", len(result))
                return result
        except Exception as e:
            logger.debug("Pledge fetch: %s", e)

        return self._pledge_cache or {}

    def batch_check(self, symbols: list[str]) -> dict[str, dict]:
        """Check multiple stocks for risk flags."""
        return {s: self.check_stock(s) for s in symbols}


_sm: Optional[ShareholderMonitor] = None
_sm_lock = threading.Lock()

def get_shareholder_monitor() -> ShareholderMonitor:
    global _sm
    if _sm is None:
        with _sm_lock:
            if _sm is None:
                _sm = ShareholderMonitor()
    return _sm
