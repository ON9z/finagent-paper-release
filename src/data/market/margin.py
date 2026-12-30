"""Margin / short-selling data fetcher.

Fetches daily aggregate margin-trading and short-selling balances via
AKShareClient and stores into the MarginTrading ORM model via MarginRepo.
"""

import logging
import math
from datetime import date, datetime
from typing import Optional

from sqlalchemy import select

from src.data.sources.akshare_client import AKShareClient
from src.data.storage.models import MarginTrading
from src.data.storage.repositories import MarginRepo

logger = logging.getLogger(__name__)

# Helpers — imported from shared module (was duplicated across 6 files)

from src.data.market._helpers import determine_market as _determine_market
from src.data.market._helpers import parse_date as _parse_date
from src.data.market._helpers import safe_float as _safe_float

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_margin_data(
    client: AKShareClient,
    repo: MarginRepo,
    start_date: str,
    end_date: str,
) -> int:
    """Fetch margin trading and short-selling balances and upsert into
    ``margin_trading``.

    Fetches data from both Shanghai (SSE) and Shenzhen (SZSE) exchanges and
    aggregates the totals per date.  Each exchange is fetched separately and
    the values are summed where both exchanges provide the same metric.

    Calls:
        AKShareClient.stock_margin_detail_sse(date)
        AKShareClient.stock_margin_detail_szse(date)

    Parameters
    ----------
    start_date : str
        Start date in YYYYMMDD format.
    end_date : str
        End date in YYYYMMDD format.

    Returns
    -------
    int
        Number of margin-trading records inserted or updated.
    """
    try:
        d_start = _parse_date(start_date)
        d_end = _parse_date(end_date)
    except ValueError as exc:
        logger.error("Invalid date range [%s, %s]: %s", start_date, end_date, exc)
        return 0

    # Fetch combined margin data from both exchanges via the client
    try:
        df = client.get_margin_data(start_date=start_date, end_date=end_date)
    except Exception as exc:
        logger.error("Failed to fetch margin data: %s", exc, exc_info=True)
        return 0

    if df is None or df.empty:
        logger.warning("No margin data fetched for [%s, %s]", start_date, end_date)
        return 0

    count = 0
    session = repo.session
    try:
        for _, row in df.iterrows():
            raw_date = row.get("date")
            try:
                d = _parse_date(raw_date)
            except (ValueError, KeyError):
                continue

            existing = session.execute(
                select(MarginTrading).where(MarginTrading.date == d)
            ).scalars().first()

            margin_balance = _safe_float(row.get("margin_balance"))
            margin_buy = _safe_float(row.get("margin_buy"))
            short_balance = _safe_float(row.get("short_balance"))

            if existing is not None:
                if margin_balance is not None:
                    existing.margin_balance = margin_balance
                if margin_buy is not None:
                    existing.margin_buy = margin_buy
                if short_balance is not None:
                    existing.short_balance = short_balance
                if margin_balance is not None and short_balance is not None:
                    existing.total_balance = margin_balance + short_balance
                existing.created_at = datetime.now()
            else:
                record = MarginTrading(
                    date=d,
                    margin_balance=margin_balance,
                    margin_buy=margin_buy,
                    short_balance=short_balance,
                    total_balance=_safe_float(
                        (margin_balance or 0) + (short_balance or 0)
                    ),
                    created_at=datetime.now(),
                )
                session.add(record)
            count += 1

        session.commit()
        logger.info(
            "fetch_margin_data(%s, %s): %d records upserted",
            start_date, end_date, count,
        )
    except Exception as exc:
        session.rollback()
        logger.error("Error upserting margin data: %s", exc, exc_info=True)
        return 0

    return count


# ---------------------------------------------------------------------------
# Note: _fetch_exchange_margin and _build_date_map helpers removed — the
# AKShareClient.get_margin_data() method now handles both exchanges internally.
# ---------------------------------------------------------------------------
