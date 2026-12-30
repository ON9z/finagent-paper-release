"""限售股解禁数据 — 东方财富直连（防鳄鱼踩雷）。

数据源: RPT_LIFT_STAGE（限售解禁计划）
关键字段:
  SECURITY_CODE    — 股票代码
  FREE_DATE        — 解禁日期
  CURRENT_FREE_SHARES — 本次解禁股数
  LIFT_MARKET_CAP  — 解禁市值(元)
  FREE_SHARES_TYPE — 解禁类型(首发/定增/股权激励等)

用途: 重仓股解禁前应减仓或暂避（解禁=供给冲击，通常砸盘）。

Usage:
    from src.data.unlock_fetcher import UnlockFetcher
    uf = UnlockFetcher()
    upcoming = uf.get_upcoming(days=7)
    # [{"symbol": "300750", "free_date": "2026-08-20", "market_cap": 5000000000, ...}, ...]
"""

import json, threading, urllib.request
from datetime import date, datetime, timedelta
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

API_URL = ("https://datacenter-web.eastmoney.com/api/data/v1/get"
           "?reportName=RPT_LIFT_STAGE&columns=ALL"
           "&pageNumber={page}&pageSize=500"
           "&sortColumns=FREE_DATE&sortTypes=-1")  # 降序: 最远未来在前, 需翻页到近期
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.eastmoney.com"}
CACHE_TTL = 86400  # 24小时


class UnlockFetcher:
    """限售解禁数据获取器。"""

    def __init__(self):
        self._cache: Optional[list] = None
        self._cache_time: float = 0
        self._lock = threading.Lock()

    def get_upcoming(self, days: int = 7, force: bool = False) -> list[dict]:
        """拉取未来 N 天内的限售解禁（降序翻页到近期）。返回 list[dict]。"""
        import time
        now = time.time()
        with self._lock:
            if not force and self._cache and (now - self._cache_time) < CACHE_TTL:
                return self._cache

        try:
            today = date.today()
            cutoff = today + timedelta(days=days)
            rows = []
            # 降序翻页(每页500行, 最远未来在前), 直到翻到 today 之前
            for page in range(1, 11):  # 最多10页
                url = API_URL.format(page=page)
                req = urllib.request.Request(url, headers=HEADERS)
                raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
                d = json.loads(raw)
                data = (d.get("result") or {}).get("data") or []
                if not data:
                    break
                earliest = str(data[-1].get("FREE_DATE", ""))[:10]
                for r in data:
                    free_date_str = str(r.get("FREE_DATE", ""))[:10]
                    if not free_date_str or free_date_str.startswith("1900"):
                        continue
                    try:
                        free_date = date.fromisoformat(free_date_str)
                    except ValueError:
                        continue
                    if today <= free_date <= cutoff:
                        # LIFT_MARKET_CAP 单位是万元 → 转成元
                        cap_wan = float(r.get("LIFT_MARKET_CAP", 0) or 0)
                        rows.append({
                            "symbol": str(r.get("SECURITY_CODE", "")).zfill(6),
                            "free_date": free_date_str,
                            "free_shares": float(r.get("CURRENT_FREE_SHARES", 0) or 0),
                            "market_cap": cap_wan * 1e4,  # 万→元
                            "free_type": r.get("FREE_SHARES_TYPE", ""),
                        })
                # 本页最早日期已早于 today → 不再翻页
                if earliest < str(today):
                    break

            rows.sort(key=lambda x: x["free_date"])
            with self._lock:
                self._cache = rows
                self._cache_time = now
            return rows
        except Exception as e:
            logger.debug("Unlock fetch: %s", e)
            return self._cache or []

    def check_portfolio_risk(self, symbols: list[str], days: int = 7) -> list[dict]:
        """检查持仓股是否有未来 N 天内的大额解禁。返回风险列表。"""
        upcoming = self.get_upcoming(days)
        symbol_set = set(symbols)
        risks = []
        for r in upcoming:
            if r["symbol"] in symbol_set and r["market_cap"] > 1e9:  # 解禁市值>10亿
                risks.append(r)
        return risks


_uf: Optional[UnlockFetcher] = None
_uf_lock = threading.Lock()

def get_unlock_fetcher() -> UnlockFetcher:
    global _uf
    if _uf is None:
        with _uf_lock:
            if _uf is None:
                _uf = UnlockFetcher()
    return _uf
