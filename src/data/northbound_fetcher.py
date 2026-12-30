"""Northbound capital flow fetcher — Sina-backed, daemon-injectable.

Provides daily northbound net flow for Hunter signal modulation.
Falls back gracefully when data is unavailable.
"""
import json
import sqlite3
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from src.utils.config_loader import get_data_dir
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

HEADERS = {
    "Referer": "https://finance.sina.com.cn",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
}

# Cache TTL: 1 hour (refetch every hour during trading)
_CACHE: dict = {"data": None, "timestamp": 0}


def _fetch_eastmoney() -> Optional[dict]:
    """Fetch northbound flow from Eastmoney K-line API (沪股通+深股通合并)."""
    url = (
        "https://push2his.eastmoney.com/api/qt/kamt.kline/get"
        "?fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f55,f56"
        "&klt=101&lmt=1&ut=b2884a393a59ad64002292a3e90d46a5"
    )
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    data = json.loads(raw)
    klines = (data.get("data") or {}).get("klines") or []
    if not klines:
        return None
    # K-line: date,net_sh,buy_sh,sell_sh,net_sz,buy_sz,sell_sz (万元)
    parts = klines[-1].split(",")
    if len(parts) < 7:
        return None
    net_sh = float(parts[1]); net_sz = float(parts[4])
    net = net_sh + net_sz
    return {
        "net_flow_rmb": net * 1e4,  # 万→元
        "buy_amount": (float(parts[2]) + float(parts[5])) * 1e4,
        "sell_amount": (float(parts[3]) + float(parts[6])) * 1e4,
        "source": "eastmoney",
    }


def _fetch_sina() -> Optional[dict]:
    """Fetch northbound flow from Sina JSONP API (fallback)."""
    url = (
        "https://finance.sina.com.cn/realstock/company/hsgt/hsgt_block/jsonp.php"
        "?callback=hsgt_data"
    )
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read().decode("gbk", errors="replace")
    if not raw or "hsgt_data" not in raw:
        return None
    json_start = raw.index("{"); json_end = raw.rindex("}") + 1
    data = json.loads(raw[json_start:json_end])
    net = float(data.get("netInflow", 0))
    return {
        "net_flow_rmb": net * 1e4,
        "buy_amount": float(data.get("buyAmount", 0)) * 1e4,
        "sell_amount": float(data.get("sellAmount", 0)) * 1e4,
        "source": "sina",
    }


def fetch_northbound_daily() -> Optional[dict]:
    """Fetch today's northbound flow summary from Sina.

    Returns:
        {'net_flow_rmb': float, 'buy_amount': float, 'sell_amount': float,
         'consecutive_inflow_days': int, 'source': 'sina'}
        or None on failure.
    """
    import time
    now = time.time()
    if _CACHE["data"] and (now - _CACHE["timestamp"]) < 3600:
        return _CACHE["data"]

    # Try Eastmoney first (primary), fall back to Sina
    for attempt, fetcher in enumerate([
        _fetch_eastmoney,
        _fetch_sina,
    ]):
        try:
            result = fetcher()
            if result:
                _CACHE["data"] = result
                _CACHE["timestamp"] = now
                return result
        except urllib.error.HTTPError:
            continue  # Try next source
        except Exception:
            continue

    return None


def get_consecutive_inflow_days() -> int:
    """Check how many consecutive days northbound has been net inflow."""
    try:
        db = get_data_dir() / "database" / "market_data.db"
        conn = sqlite3.connect(str(db))
        rows = conn.execute(
            "SELECT date, net_flow_rmb FROM northbound_flow ORDER BY date DESC LIMIT 10"
        ).fetchall()
        conn.close()

        if not rows:
            # Table empty — try fetching live data instead
            live = fetch_northbound_daily()
            return 1 if (live and live.get("net_flow_rmb", 0) > 0) else 0

        count = 0
        for _, flow in rows:
            if flow and float(flow) > 0:
                count += 1
            else:
                break
        return count
    except Exception:
        return 0


def store_northbound_flow(net_flow_rmb: float, buy_amount: float = 0,
                          sell_amount: float = 0, trade_date: str = None) -> bool:
    """Store daily northbound flow into market_data DB."""
    try:
        from src.data.storage.database import get_session
        from src.data.storage.models import NorthboundFlow
        session = get_session()
        d = trade_date or str(date.today())
        existing = session.query(NorthboundFlow).filter(
            NorthboundFlow.date == d
        ).first()
        if existing:
            existing.net_flow_rmb = net_flow_rmb
            existing.buy_amount = buy_amount
            existing.sell_amount = sell_amount
        else:
            session.add(NorthboundFlow(
                date=d, net_flow_rmb=net_flow_rmb,
                buy_amount=buy_amount, sell_amount=sell_amount,
            ))
        session.commit()
        session.close()
        return True
    except Exception as e:
        logger.debug("Store northbound: %s", e)
        return False
