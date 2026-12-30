"""主力控盘 (Main Force Control) — shareholder concentration analysis.

Fetches from Eastmoney F10 API:
  - HOLDER_TOTAL_NUM: 股东户数
  - TOTAL_NUM_RATIO: 股东户数变化率 (%)
  - AVG_FREESHARES_RATIO: 户均持股变化率 (%)
  - HOLD_FOCUS: 集中度标签
  - HOLD_RATIO_TOTAL: 机构持股占比 (%)

Signal interpretation:
  - 股东户数减少 (TOTAL_NUM_RATIO < 0) → 筹码集中 → 主力吸筹 → bullish
  - 户均持股增加 (AVG_FREESHARES_RATIO > 0) → 集中 → bullish
  - 机构持股占比 > 50% → 机构主导 → 控盘程度高

Usage:
    from src.data.control import ControlFetcher
    cf = ControlFetcher()
    control = cf.get_control("600519")
    # {"holder_num": 243159, "holder_change": -4.98, "control_score": 0.7, ...}
"""

import gzip, json, threading, time, urllib.request
from datetime import datetime
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

F10_URL = ("https://emweb.securities.eastmoney.com/PC_HSF10/ShareholderResearch/"
           "PageAjax?code={market}{code}")
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://emweb.securities.eastmoney.com"}
CACHE_TTL = 86400  # 24h — shareholder data is quarterly


def _read_json(resp) -> dict:
    """读取 HTTP 响应并解析 JSON，自动处理东财偶发的 gzip 压缩。"""
    raw = resp.read()
    if raw[:2] == b"\x1f\x8b":  # gzip magic
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


class ControlFetcher:
    """主力控盘 degree via shareholder concentration."""

    def __init__(self):
        self._cache: dict[str, dict] = {}
        self._cache_time: dict[str, float] = {}
        self._lock = threading.Lock()

    def _market_prefix(self, code: str) -> str:
        c = code[0]
        return "SZ" if c in ("0", "3", "2") else "SH"

    def get_control(self, code: str, force: bool = False) -> Optional[dict]:
        """Get shareholder concentration / main force control. Returns dict or None."""
        now = time.time()
        with self._lock:
            if not force and code in self._cache:
                if now - self._cache_time.get(code, 0) < CACHE_TTL:
                    return self._cache[code]

        try:
            market = self._market_prefix(code)
            url = F10_URL.format(market=market, code=code)
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = _read_json(resp)

            gdrs = data.get("gdrs") or []
            if not gdrs:
                return None

            latest = gdrs[0]

            holder_num = self._to_float(latest.get("HOLDER_TOTAL_NUM"))
            holder_change = self._to_float(latest.get("TOTAL_NUM_RATIO"))  # %
            avg_share_change = self._to_float(latest.get("AVG_FREESHARES_RATIO"))  # %
            hold_ratio = self._to_float(latest.get("HOLD_RATIO_TOTAL"))  # %
            hold_focus = latest.get("HOLD_FOCUS", "") or ""
            avg_hold_amt = self._to_float(latest.get("AVG_HOLD_AMT"))

            # Compute control score 0-1
            score = self._score_control(holder_change, avg_share_change, hold_ratio)

            # Trend analysis
            if len(gdrs) >= 2:
                prev = gdrs[1]
                prev_holder = self._to_float(prev.get("HOLDER_TOTAL_NUM"))
                holder_trend = "accumulating" if holder_num < prev_holder else "distributing"
            else:
                holder_trend = "unknown"

            result = {
                "symbol": code,
                "report_date": str(latest.get("END_DATE", ""))[:10],
                "holder_num": int(holder_num),
                "holder_change_pct": round(holder_change, 2),
                "avg_share_change_pct": round(avg_share_change, 2),
                "institutional_hold_pct": round(hold_ratio, 2),
                "hold_focus": hold_focus,
                "avg_hold_amount": round(avg_hold_amt, 0),
                "control_score": round(score, 2),
                "holder_trend": holder_trend,
                "fetched_at": datetime.now().isoformat(),
            }

            with self._lock:
                self._cache[code] = result
                self._cache_time[code] = now
            return result

        except Exception as e:
            logger.debug("Control fetch %s: %s", code, e)
            return None

    def get_cached(self, code: str) -> Optional[dict]:
        """**只读缓存**；未命中/过期 ⇒ None。**绝不发网络。**

        供**不可阻塞**的路径使用（trading_daemon._grade_signals 的 tick 线程）。
        背景与三条不变量见 src/data/prefetch.py 顶部 docstring（总账 N10）。
        """
        now = time.time()
        with self._lock:
            if code in self._cache and now - self._cache_time.get(code, 0) < CACHE_TTL:
                return self._cache[code]
        return None

    @staticmethod
    def _to_float(val, default: float = 0.0) -> float:
        """None/空串/非法值安全转 float（东财字段常返回 JSON null）。"""
        if val is None or val == "" or val == "-":
            return default
        try:
            return float(val)
        except (ValueError, TypeError):
            return default

    @staticmethod
    def _score_control(holder_change: float, avg_share_change: float,
                       institutional_hold: float) -> float:
        """Compute main-force control score 0-1.

        Components:
          - 户数减少 (holder_change < 0): 筹码集中 → +0.4
          - 户均持股增加 (avg_share_change > 0): 集中 → +0.3
          - 机构持股占比高 (institutional_hold > 50%): 机构主导 → +0.3
        """
        score = 0.5  # Neutral base

        # 股东户数变化
        if holder_change < -5:
            score += 0.20  # Strong accumulation
        elif holder_change < 0:
            score += 0.10
        elif holder_change > 5:
            score -= 0.20  # Strong distribution
        elif holder_change > 0:
            score -= 0.10

        # 户均持股变化
        if avg_share_change > 5:
            score += 0.15
        elif avg_share_change > 0:
            score += 0.08
        elif avg_share_change < -5:
            score -= 0.15

        # 机构持股占比
        if institutional_hold > 60:
            score += 0.15
        elif institutional_hold > 50:
            score += 0.10
        elif institutional_hold < 30:
            score -= 0.10

        return max(0.0, min(1.0, score))

    def get_batch_control(self, codes: list[str]) -> dict[str, dict]:
        """Fetch control data for multiple stocks."""
        results = {}
        for code in codes:
            r = self.get_control(code)
            if r:
                results[code] = r
        return results


_cf: Optional[ControlFetcher] = None
_cf_lock = threading.Lock()


def get_control_fetcher() -> ControlFetcher:
    global _cf
    if _cf is None:
        with _cf_lock:
            if _cf is None:
                _cf = ControlFetcher()
    return _cf


# ── 后台预热（2026-09-22, 总账 N10）────────────────────────────────────────
# tick 侧只调 get_cached()（绝不阻塞）；未命中把代码交给这里，网络取数在后台 daemon 线程。
_POOL = None
_POOL_LOCK = threading.Lock()


def request_prefetch(codes) -> int:
    """把一批代码交给后台预热池（**非阻塞**）。返回实际入队数。

    ⚠ lambda 里**每次调用时**才去取 `get_control_fetcher()` —— 这一条是硬约束：
      `src/replay/driver.py` 靠替换 `get_control_fetcher` 关掉实时取数，
      构造时绑定就会绕过那个注入，重放会真的打东财实时接口（未来函数）。
    """
    global _POOL
    if _POOL is None:
        with _POOL_LOCK:
            if _POOL is None:
                from src.data.prefetch import PrefetchPool
                _POOL = PrefetchPool(
                    "control",
                    lambda code: get_control_fetcher().get_control(code),
                )
    return _POOL.request(codes)
