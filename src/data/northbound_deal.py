"""北向成交总额 + 前十大活跃股 — 北向净流入消失后的替代数据。

数据源: RPT_MUTUAL_DEAL_HISTORY（沪深港通成交历史）
关键字段:
  DEAL_AMT      — 成交总额(万元) — 仍在披露
  DEAL_NUM      — 成交笔数
  LEAD_STOCKS_CODE/NAME — 前十大活跃股(净流入停止后仍披露)
  FUND_INFLOW   — 净流入(已停止披露, 恒为 None)

注意: 北向净流入自 2024/8/19 起停止披露, 这里只取成交总额和活跃股。
成交总额无方向性, 但活跃股名单仍可用于选股参考。

Usage:
    from src.data.northbound_deal import fetch_northbound_deal
    rows = fetch_northbound_deal(days=5)
"""

import json, threading, urllib.request
from datetime import date, datetime
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

API_URL = ("https://datacenter-web.eastmoney.com/api/data/v1/get"
           "?reportName=RPT_MUTUAL_DEAL_HISTORY&columns=ALL"
           "&pageNumber=1&pageSize={page_size}"
           "&sortColumns=TRADE_DATE&sortTypes=-1")
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.eastmoney.com"}
CACHE_TTL = 3600


def fetch_northbound_deal(days: int = 5, force: bool = False) -> list[dict]:
    """拉取北向成交总额 + 活跃股。返回 list[dict]。"""
    import time
    _cache = getattr(fetch_northbound_deal, "_cache", None)
    _cache_time = getattr(fetch_northbound_deal, "_cache_time", 0)
    now = time.time()
    if not force and _cache and (now - _cache_time) < CACHE_TTL:
        return _cache

    try:
        url = API_URL.format(page_size=days * 3)  # 3类(沪股通/深股通/合计) × days
        req = urllib.request.Request(url, headers=HEADERS)
        raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
        d = json.loads(raw)
        data = (d.get("result") or {}).get("data") or []
        rows = []
        for r in data:
            deal_amt = r.get("DEAL_AMT")
            if deal_amt is None:
                continue
            rows.append({
                "date": str(r.get("TRADE_DATE", ""))[:10],
                "mutual_type": r.get("MUTUAL_TYPE", ""),
                "deal_amt": float(deal_amt),                    # 成交总额(万)
                "deal_num": float(r.get("DEAL_NUM", 0) or 0),   # 成交笔数
                "lead_stock_code": r.get("LEAD_STOCKS_CODE", ""),
                "lead_stock_name": r.get("LEAD_STOCKS_NAME", ""),
                "lead_change_rate": float(r.get("LS_CHANGE_RATE", 0) or 0),
            })
        fetch_northbound_deal._cache = rows
        fetch_northbound_deal._cache_time = now
        return rows
    except Exception as e:
        logger.debug("Northbound deal fetch: %s", e)
        return _cache or []
