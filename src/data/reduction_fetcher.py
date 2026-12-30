"""股东减持公告 — 东方财富公告接口(防踩雷: 减持预披露 → 强制清仓)。

数据源: np-anotice-stock.eastmoney.com 公告接口(ann_type=A 全部公告),
  客户端筛标题含「减持」的公告, 用 codes[].stock_code 精确匹配持仓股。
  减持公告(预披露/减持计划)是供给冲击的前瞻信号, 通常砸盘, 比解禁更直接。

Usage:
    from src.data.reduction_fetcher import ReductionFetcher
    rf = ReductionFetcher()
    recent = rf.get_recent_reductions(days=7)
    # [{"symbol": "301429", "title": "森泰股份:关于股东股份减持计划...",
    #   "notice_date": "2026-08-31"}, ...]
"""

import json, threading, urllib.request
from datetime import date, datetime, timedelta
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

API_URL = ("https://np-anotice-stock.eastmoney.com/api/security/ann"
           "?sr=-1&page_size=100&page_index={page}"
           "&ann_type=A&client_source=web&f_node=0&s_node=0")
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.eastmoney.com"}
CACHE_TTL = 86400  # 24小时
_PAGES = 3  # 最多翻 3 页(300 条公告), 覆盖最近 1~2 个交易日


class ReductionFetcher:
    """股东减持公告获取器(东方财富公告接口, 客户端筛「减持」标题)。"""

    def __init__(self):
        self._cache: Optional[list] = None
        self._cache_time: float = 0
        self._lock = threading.Lock()

    def get_recent_reductions(self, days: int = 7, force: bool = False) -> list[dict]:
        """拉取最近 N 天内的股东减持公告。返回 list[dict]。

        只保留标题含「减持」且不含「增持」的公告(避免增持/混合误判),
        并按 codes[].stock_code 展开成 6 位代码。
        """
        import time
        now = time.time()
        with self._lock:
            if not force and self._cache is not None and (now - self._cache_time) < CACHE_TTL:
                return self._cache

        today = date.today()
        rows: list[dict] = []
        seen: set[tuple[str, str]] = set()
        try:
            for page in range(1, _PAGES + 1):
                url = API_URL.format(page=page)
                req = urllib.request.Request(url, headers=HEADERS)
                raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
                d = json.loads(raw)
                lst = (d.get("data") or {}).get("list") or []
                if not lst:
                    break
                for it in lst:
                    title = it.get("title") or ""
                    if "减持" not in title or "增持" in title:
                        continue  # 只认减持、不认增持/混合
                    nd = str(it.get("notice_date", ""))[:10]
                    if not nd:
                        continue
                    try:
                        notice_date = date.fromisoformat(nd)
                    except ValueError:
                        continue
                    # 只取近期(含预披露的前置日期): today-days ~ today+7
                    if notice_date < today - timedelta(days=days) or notice_date > today + timedelta(days=7):
                        continue
                    for c in (it.get("codes") or []):
                        code = str(c.get("stock_code", "")).zfill(6)
                        if not code or code.startswith("A"):  # 未上市/预披露用 A 开头
                            continue
                        key = (code, nd)
                        if key in seen:
                            continue
                        seen.add(key)
                        rows.append({
                            "symbol": code,
                            "title": title[:80],
                            "notice_date": nd,
                        })
        except Exception as e:
            logger.debug("Reduction fetch: %s", e)
            return self._cache or []

        with self._lock:
            self._cache = rows
            self._cache_time = now
        return rows

    def check_portfolio_risk(self, symbols: list[str], days: int = 7) -> list[dict]:
        """检查持仓股是否有最近 N 天内的股东减持公告。返回风险列表。"""
        recent = self.get_recent_reductions(days)
        symbol_set = set(symbols)
        return [r for r in recent if r["symbol"] in symbol_set]


_rf: Optional[ReductionFetcher] = None
_rf_lock = threading.Lock()


def get_reduction_fetcher() -> ReductionFetcher:
    global _rf
    if _rf is None:
        with _rf_lock:
            if _rf is None:
                _rf = ReductionFetcher()
    return _rf
