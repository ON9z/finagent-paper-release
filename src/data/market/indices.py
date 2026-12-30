"""Index data fetcher -- market index list + daily OHLCV.

Fetches Chinese market index master data and daily values via AKShareClient,
then transforms and stores into Index / IndexDaily ORM models via IndexRepo.
"""

import logging
import math
from datetime import date, datetime
from typing import Optional

from sqlalchemy import select

from src.data.sources.akshare_client import AKShareClient
from src.data.storage.models import Index as MarketIndex
from src.data.storage.models import IndexDaily
from src.data.storage.repositories import IndexRepo

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Major index codes (primary market benchmarks)
# ---------------------------------------------------------------------------

MAJOR_INDEX_CODES: list[str] = [
    "000001",  # SSE Composite (上证综指)
    "000016",  # SSE 50 (上证50)
    "000300",  # CSI 300 (沪深300)
    "000688",  # STAR 50 (科创50)
    "000852",  # CSI 1000 (中证1000)
    "399001",  # SZSE Component (深证成指)
    "399006",  # ChiNext (创业板指)
]

# Helpers — imported from shared module (was duplicated across 6 files)

from src.data.market._helpers import determine_market as _determine_market
from src.data.market._helpers import parse_date as _parse_date
from src.data.market._helpers import safe_float as _safe_float

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_index_list(client: AKShareClient, repo: IndexRepo) -> int:
    """Fetch available market indices and upsert into ``market_indices``.

    Calls AKShareClient.index_stock_info().

    Returns
    -------
    int
        Number of index records inserted or updated.
    """
    try:
        df = client.get_index_list()
    except Exception as exc:
        logger.error("Failed to call get_index_list: %s", exc, exc_info=True)
        return 0

    if df is None or df.empty:
        logger.warning("get_index_list returned an empty DataFrame")
        return 0

    count = 0
    session = repo.session
    try:
        for _, row in df.iterrows():
            code = str(row.get("code", "")).strip()
            name = str(row.get("name", "")).strip()

            if not code or code.lower() in ("nan", "none"):
                continue

            market = _determine_market(code)

            existing = session.get(MarketIndex, code)
            if existing is not None:
                existing.name = name
                existing.market = market
                existing.updated_at = datetime.now()
            else:
                idx = MarketIndex(
                    code=code,
                    name=name,
                    market=market,
                    updated_at=datetime.now(),
                )
                session.add(idx)
            count += 1

        session.commit()
        logger.info("fetch_index_list: stored %d indices", count)
    except Exception as exc:
        session.rollback()
        logger.error("Error while upserting index list: %s", exc, exc_info=True)
        return 0

    return count


def fetch_index_daily(
    client: AKShareClient,
    repo: IndexRepo,
    symbol: str,
    start_date: str,
    end_date: str,
) -> int:
    """Fetch daily OHLCV data for one index and upsert into ``index_daily``.

    Parameters
    ----------
    symbol : str
        Index code, e.g. ``"000001"`` for SSE Composite.
    start_date : str
        Start date in YYYYMMDD format.
    end_date : str
        End date in YYYYMMDD format.

    Returns
    -------
    int
        Number of daily records inserted or updated.
    """
    try:
        df = client.get_index_daily(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
        )
    except Exception as exc:
        logger.error(
            "get_index_daily failed for %s [%s-%s]: %s",
            symbol, start_date, end_date, exc, exc_info=True,
        )
        return 0

    if df is None or df.empty:
        logger.debug("No daily data for index %s in [%s, %s]", symbol, start_date, end_date)
        return 0

    count = 0
    session = repo.session
    try:
        for _, row in df.iterrows():
            try:
                trade_date = _parse_date(row.get("date"))
            except (ValueError, KeyError):
                continue

            # IndexDaily primary key is auto-inc "id"; upsert by (code, date)
            existing = session.execute(
                select(IndexDaily).where(
                    IndexDaily.code == symbol,
                    IndexDaily.date == trade_date,
                )
            ).scalars().first()

            if existing is not None:
                existing.open = _safe_float(row.get("open"))
                existing.high = _safe_float(row.get("high"))
                existing.low = _safe_float(row.get("low"))
                existing.close = _safe_float(row.get("close"))
                existing.pre_close = _safe_float(row.get("pre_close"))
                existing.volume = _safe_float(row.get("volume"))
                existing.amount = _safe_float(row.get("amount"))
                existing.change_pct = _safe_float(row.get("change_pct"))
                existing.pe = _safe_float(row.get("pe"))
                existing.pb = _safe_float(row.get("pb"))
            else:
                record = IndexDaily(
                    code=symbol,
                    date=trade_date,
                    open=_safe_float(row.get("open")),
                    high=_safe_float(row.get("high")),
                    low=_safe_float(row.get("low")),
                    close=_safe_float(row.get("close")),
                    pre_close=_safe_float(row.get("pre_close")),
                    volume=_safe_float(row.get("volume")),
                    amount=_safe_float(row.get("amount")),
                    change_pct=_safe_float(row.get("change_pct")),
                    pe=_safe_float(row.get("pe")),
                    pb=_safe_float(row.get("pb")),
                )
                session.add(record)
            count += 1

        session.commit()
        logger.debug("fetch_index_daily(%s): %d records upserted", symbol, count)
    except Exception as exc:
        session.rollback()
        logger.error(
            "Error upserting index daily for %s: %s", symbol, exc, exc_info=True,
        )
        return 0

    return count


def fetch_major_indices_daily(
    client: AKShareClient,
    repo: IndexRepo,
    date_str: str,
) -> int:
    """Fetch daily data for all major market indices on a single date.

    Parameters
    ----------
    date_str : str
        Trading date in YYYYMMDD format.

    Returns
    -------
    int
        Total number of index-daily records inserted or updated across all
        major indices.
    """
    total = 0
    for code in MAJOR_INDEX_CODES:
        cnt = fetch_index_daily(
            client, repo,
            symbol=code,
            start_date=date_str,
            end_date=date_str,
        )
        total += cnt

    logger.info(
        "fetch_major_indices_daily(%s): %d total records across %d indices",
        date_str, total, len(MAJOR_INDEX_CODES),
    )
    return total
