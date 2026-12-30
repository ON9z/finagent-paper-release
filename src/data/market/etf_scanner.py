"""ETF scanner — discover all active ETFs via Sina API batch scanning.

Scans known ETF code ranges and discovers which ones are actively trading.
Results are stored in the stocks table with ETF-type identification.

Optimization: Full scan cached for 24h. Daily incremental scan checks only
newly-issued codes near the upper end of each range.
"""

import json
import time as time_module
from datetime import date, timedelta
from pathlib import Path

from src.data.sources.sina_client import SinaClient
from src.data.storage.database import get_session
from src.data.storage.models import Stock
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# Cache file for last full scan — uses configured data directory
def _get_etf_cache_path() -> Path:
    try:
        from src.utils.config_loader import get_data_dir
        return get_data_dir() / "cache" / "etf_scan_cache.json"
    except Exception:
        return Path(__file__).parent.parent.parent.parent / "data" / "cache" / "etf_scan_cache.json"

CACHE_FILE = _get_etf_cache_path()
CACHE_DIR = CACHE_FILE.parent

# Known ETF code ranges (A-share market)
ETF_RANGES = [
    # Shanghai ETFs
    ("510000", "511999"),   # Equity ETFs
    ("512000", "513999"),   # Sector/Thematic ETFs
    ("515000", "516999"),   # Theme ETFs
    ("517000", "517999"),   # New energy etc
    ("518000", "518999"),   # Gold/Commodity ETFs
    ("560000", "563999"),   # STAR/ChiNext ETFs
    ("588000", "588999"),   # STAR Market ETFs
    # Shenzhen ETFs
    ("159000", "159999"),   # All SZ ETFs
    ("160000", "160999"),   # LOFs
    ("161000", "161999"),   # LOFs
    ("162000", "162999"),   # LOFs
]

BATCH_SIZE = 50  # Sina allows ~50 per request


def discover_all_etfs() -> list[dict]:
    """Scan all ETF code ranges and discover active ETFs.

    Returns list of {code, name, market} for each discovered ETF.
    """
    sc = SinaClient(cache_enabled=False, rate_limit_per_minute=60)
    discovered = []

    for start_str, end_str in ETF_RANGES:
        start = int(start_str)
        end = int(end_str)
        codes = [str(c).zfill(6) for c in range(start, end + 1)]

        # Scan in batches
        for i in range(0, len(codes), BATCH_SIZE):
            batch = codes[i:i + BATCH_SIZE]
            try:
                quotes = sc.get_stock_quotes(batch)
                if quotes is not None and len(quotes) > 0:
                    for _, row in quotes.iterrows():
                        code = str(row["code"])
                        name = str(row["name"])
                        if name and name != code and len(name) > 1:
                            market = "SH" if code[0] in ("5", "6") else "SZ"
                            discovered.append({
                                "code": code, "name": name, "market": market,
                            })
                logger.debug("ETF scan batch", start=start_str,
                            batch=i // BATCH_SIZE, found=len(discovered))
            except Exception as e:
                logger.warning("ETF scan batch failed",
                              start=start_str, error=str(e))
                continue

    logger.info("ETF scan complete", total=len(discovered))
    return discovered


def _load_scan_cache() -> dict:
    """Load last scan time from cache file."""
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        if CACHE_FILE.exists():
            with open(CACHE_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    return {"last_full_scan": None, "etf_count": 0}


def _save_scan_cache(data: dict):
    """Save scan state to cache file."""
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        with open(CACHE_FILE, "w") as f:
            json.dump(data, f, default=str)
    except Exception:
        pass


def update_etf_database(force_full: bool = False) -> dict:
    """Update ETF database with smart caching.

    - First run: full scan (~60s with optimized rate limiting)
    - Subsequent runs (same day): skip (cached)
    - Daily update: quick incremental scan of recent code ranges only (~10s)

    Args:
        force_full: Force a full rescan regardless of cache.

    Returns {"discovered": int, "added": int, "total": int, "scan_mode": str}
    """
    cache = _load_scan_cache()
    today_str = str(date.today())

    # If already scanned today and not forced, skip
    if not force_full and cache.get("last_full_scan") == today_str:
        session = get_session()
        total = session.query(Stock).count()
        session.close()
        logger.info("ETF scan skipped (cached today)", total=total)
        return {"discovered": 0, "added": 0, "total": total, "scan_mode": "cached"}

    # Check if we need full scan or can do incremental
    last_scan = cache.get("last_full_scan")
    if last_scan and not force_full:
        # Incremental: only scan newest code segments
        discovered = _incremental_scan()
    else:
        # Full scan
        discovered = discover_all_etfs()

    # Update database
    session = get_session()
    added = 0
    for etf in discovered:
        try:
            existing = session.query(Stock).filter(
                Stock.code == etf["code"]
            ).first()
            if not existing:
                s = Stock(code=etf["code"], name=etf["name"],
                         market=etf["market"])
                session.add(s)
                session.flush()
                added += 1
        except Exception:
            session.rollback()
            continue
    session.commit()
    total = session.query(Stock).count()
    session.close()

    # Update cache
    _save_scan_cache({
        "last_full_scan": today_str,
        "etf_count": total,
    })

    logger.info("ETF update complete", discovered=len(discovered),
                added=added, total=total)
    return {"discovered": len(discovered), "added": added,
            "total": total, "scan_mode": "full" if not last_scan else "incremental"}


def _incremental_scan() -> list[dict]:
    """Fast incremental scan — only most recent ETF code ranges."""
    sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
    discovered = []

    # Only scan newest segments where new ETFs are issued
    new_ranges = [
        ("588800", "589999"),  # New STAR ETFs
        ("563500", "563999"),  # New index ETFs
        ("561500", "561999"),  # New sector ETFs
        ("517500", "517999"),  # New theme ETFs
        ("516500", "516999"),  # New industry ETFs
        ("159900", "159999"),  # New SZ ETFs
    ]

    etf_kw = ['ETF', 'etf', '指数', 'LOF', 'lof']

    for start_str, end_str in new_ranges:
        start = int(start_str)
        end = int(end_str)
        codes = [str(c).zfill(6) for c in range(start, end + 1)]
        BATCH = 50
        for i in range(0, len(codes), BATCH):
            batch = codes[i:i + BATCH]
            try:
                quotes = sc.get_stock_quotes(batch)
                if quotes is not None and len(quotes) > 0:
                    for _, row in quotes.iterrows():
                        code = str(row['code'])
                        name = str(row['name'])
                        if name and name != code and len(name) > 1:
                            if any(kw.lower() in name.lower() for kw in etf_kw):
                                if '申赎' not in name and '资金' not in name:
                                    market = "SH" if code[0] in ("5", "6") else "SZ"
                                    discovered.append({
                                        "code": code, "name": name, "market": market,
                                    })
            except Exception:
                continue

    logger.info("Incremental ETF scan done", found=len(discovered))
    return discovered
