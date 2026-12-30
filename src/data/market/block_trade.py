"""大宗交易数据获取 — Eastmoney datacenter JSON 接口。

大宗交易（block trade）是机构/大股东通过专用席位的大额交易，
溢价/折价率 + 买卖席位是重要的机构异动信号。

数据源: datacenter-web.eastmoney.com RPT_DATA_BLOCKTRADE 报表（普通 HTTP，无需反检测）。
落库: block_trades 独立表（不碰现有任何表）。
"""

import json
import sqlite3
import urllib.request
from datetime import date, datetime

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def init_table():
    """创建 block_trades 表（独立表，幂等）。"""
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")  # 容忍并发的 ps/pcf 或 web_server 写锁
    conn.execute("""
        CREATE TABLE IF NOT EXISTS block_trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            code TEXT,
            name TEXT,
            deal_price REAL,
            premium_ratio REAL,
            deal_volume REAL,
            deal_amt REAL,
            buyer_name TEXT,
            seller_name TEXT,
            close_price REAL,
            change_pct REAL,
            created_at TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_bt_date ON block_trades(date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_bt_code ON block_trades(code)")
    conn.commit()
    conn.close()


def fetch_block_trades_direct(trade_date: str) -> int:
    """抓取某日大宗交易明细并落库（幂等：先清空当天再插入）。

    Args:
        trade_date: 交易日期 YYYY-MM-DD 或 YYYYMMDD。

    Returns:
        落库记录数。
    """
    from src.data.market._helpers import (
        parse_date as _parse_date,
        safe_float as _safe_float,
        fetch_datacenter_paged,
    )

    d = _parse_date(trade_date)
    if d is None:
        return 0
    date_yyyy = d.strftime("%Y-%m-%d")

    # 防御性翻页: 原代码写死 pageSize=500&pageNumber=1 无翻页循环，单日超过 500 条
    # 会被静默硬截断。当前单日最多约 188 条，远低于 500，加翻页纯属防御，不影响现状。
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
        "Referer": "https://data.eastmoney.com/dzjy/",
    }

    def get_page(page: int) -> dict:
        url = (
            "https://datacenter-web.eastmoney.com/api/data/v1/get"
            "?reportName=RPT_DATA_BLOCKTRADE&columns=ALL"
            f"&filter=(TRADE_DATE%3D%27{date_yyyy}%27)"
            f"&pageSize=500&pageNumber={page}"
            "&sortColumns=DEAL_AMT&sortTypes=-1&source=WEB&client=WEB"
        )
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))

    rows = fetch_datacenter_paged(get_page, label="大宗交易")
    if not rows:
        logger.info("No block trade data for %s", trade_date)
        return 0

    init_table()
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")  # 容忍并发的写锁
    conn.execute("DELETE FROM block_trades WHERE date=?", (date_yyyy,))
    count = 0
    for row in rows:
        try:
            code = str(row.get("SECURITY_CODE", "")).strip()
            if not code:
                continue
            # 溢价率：datacenter 返回小数（-0.33 = 折价33%），统一换算成百分数（-33.0）
            premium_raw = _safe_float(row.get("PREMIUM_RATIO"))
            premium_pct = round(premium_raw * 100, 2) if premium_raw is not None else None
            conn.execute(
                """INSERT INTO block_trades
                   (date, code, name, deal_price, premium_ratio, deal_volume, deal_amt,
                    buyer_name, seller_name, close_price, change_pct, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    date_yyyy,
                    code,
                    str(row.get("SECURITY_NAME_ABBR", "")).strip() or None,
                    _safe_float(row.get("DEAL_PRICE")),
                    premium_pct,
                    _safe_float(row.get("DEAL_VOLUME")),
                    _safe_float(row.get("DEAL_AMT")),
                    str(row.get("BUYER_NAME", "")).strip() or None,
                    str(row.get("SELLER_NAME", "")).strip() or None,
                    _safe_float(row.get("CLOSE_PRICE")),
                    _safe_float(row.get("CHANGE_RATE")),
                    datetime.now().isoformat(),
                ),
            )
            count += 1
        except Exception:
            continue
    conn.commit()
    conn.close()
    logger.info("fetch_block_trades_direct(%s): %d records", trade_date, count)
    return count
