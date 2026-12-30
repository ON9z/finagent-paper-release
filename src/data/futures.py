"""Futures basis data — IC/IF/IH vs spot index spread.

Sina futures quotes use CFF_ prefix:
  CFF_IF0  — 沪深300股指期货连续 (CSI 300 futures)
  CFF_IC0  — 中证500股指期货连续 (CSI 500 futures)
  CFF_IH0  — 上证50股指期货连续  (SSE 50 futures)

Basis = futures_price - spot_index_price.
Positive basis → futures premium → bullish expectations.
Negative basis → futures discount → bearish expectations.

Usage:
    from src.data.futures import FuturesBasis
    fb = FuturesBasis()
    basis = fb.get_basis()
    # {"IF": {"futures": 4641, "spot": 4625, "basis": +16, "basis_pct": +0.35, "sentiment": "bullish"}, ...}
"""

import json, re, time, threading, urllib.request
from datetime import datetime
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

FUTURES_URL = "https://hq.sinajs.cn/list=CFF_IF0,CFF_IC0,CFF_IH0"
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://finance.sina.com.cn",
}
CACHE_TTL = 120  # 2 minutes

# Spot index mapping: futures contract → spot index code → name
FUTURES_MAP = {
    "IF": {"futures_code": "CFF_IF0", "spot_code": "000300", "name": "沪深300"},
    "IC": {"futures_code": "CFF_IC0", "spot_code": "000905", "name": "中证500"},
    "IH": {"futures_code": "CFF_IH0", "spot_code": "000016", "name": "上证50"},
}


class FuturesBasis:
    """Real-time futures basis calculator."""

    def __init__(self):
        self._cache: Optional[dict] = None
        self._cache_time: float = 0
        self._lock = threading.Lock()

    def get_basis(self, force: bool = False) -> dict[str, dict]:
        """Get basis for all three index futures. Returns {IF/IC/IH: {...}}."""
        now = time.time()
        with self._lock:
            if not force and self._cache and (now - self._cache_time) < CACHE_TTL:
                return self._cache

        try:
            # 1. Fetch futures quotes
            req = urllib.request.Request(FUTURES_URL, headers=HEADERS)
            raw = urllib.request.urlopen(req, timeout=8).read().decode("gbk")
            futures_prices = {}
            for line in raw.strip().split("\n"):
                m = re.match(r"var hq_str_CFF_(\w+)=\"(.+)\"", line)
                if m:
                    code = m.group(1)
                    fields = m.group(2).split(",")
                    if len(fields) >= 4:
                        futures_prices[code] = float(fields[3])  # current price

            # 2. Fetch spot index quotes
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=True)
            spot_codes = [v["spot_code"] for v in FUTURES_MAP.values()]
            spot_quotes = sc.get_index_quotes(spot_codes)
            spot_prices = {}
            if spot_quotes is not None and len(spot_quotes) > 0:
                for _, r in spot_quotes.iterrows():
                    spot_prices[str(r["code"])] = float(r["price"])

            # 3. Calculate basis
            result = {}
            for key, info in FUTURES_MAP.items():
                fcode = info["futures_code"].replace("CFF_", "")
                fut_price = futures_prices.get(fcode)
                spot_code = info["spot_code"]
                spot_price = spot_prices.get(spot_code)
                if fut_price and spot_price and spot_price > 0:
                    basis = round(fut_price - spot_price, 1)
                    basis_pct = round(basis / spot_price * 100, 2)
                    if basis_pct > 0.3:
                        sentiment = "bullish"
                    elif basis_pct < -0.3:
                        sentiment = "bearish"
                    else:
                        sentiment = "neutral"
                    result[key] = {
                        "futures": fut_price,
                        "spot": spot_price,
                        "basis": basis,
                        "basis_pct": basis_pct,
                        "sentiment": sentiment,
                        "name": info["name"],
                        "fetched_at": datetime.now().isoformat(),
                    }

            with self._lock:
                self._cache = result
                self._cache_time = now
            return result

        except Exception as e:
            logger.debug("Futures basis fetch failed: %s", e)
            with self._lock:
                if self._cache:
                    return self._cache
            return {}

    def get_sentiment_summary(self) -> dict:
        """Aggregate futures sentiment for market regime assessment."""
        basis = self.get_basis()
        bullish = sum(1 for v in basis.values() if v.get("sentiment") == "bullish")
        bearish = sum(1 for v in basis.values() if v.get("sentiment") == "bearish")
        if bullish >= 2:
            return {"sentiment": "bullish", "score": bullish - bearish, "detail": basis}
        elif bearish >= 2:
            return {"sentiment": "bearish", "score": bullish - bearish, "detail": basis}
        return {"sentiment": "neutral", "score": bullish - bearish, "detail": basis}


# Global singleton
_fb: Optional[FuturesBasis] = None
_fb_lock = threading.Lock()


def get_futures_basis() -> FuturesBasis:
    global _fb
    if _fb is None:
        with _fb_lock:
            if _fb is None:
                _fb = FuturesBasis()
    return _fb
