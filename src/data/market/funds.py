"""Fund data fetcher -- fund list + NAV history.

Fetches Chinese mutual-fund master data and daily net-asset-value history via
AKShareClient, then stores into Fund / FundDaily ORM models via FundRepo.
"""

import logging
import math
from datetime import date, datetime
from typing import Optional

from sqlalchemy import select

from src.data.sources.akshare_client import AKShareClient
from src.data.storage.models import Fund, FundDaily
from src.data.storage.repositories import FundRepo

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Fund type mapping dict -- akshare Chinese labels to DB values
# ---------------------------------------------------------------------------

# Commonly observed fund types from fund_name_em()
FUND_TYPE_MAP: dict[str, str] = {
    "股票型": "股票型",
    "混合型": "混合型",
    "债券型": "债券型",
    "货币型": "货币型",
    "指数型": "指数型",
    "ETF": "ETF",
    "LOF": "LOF",
    "QDII": "QDII",
    "FOF": "FOF",
}

# Helpers — imported from shared module (was duplicated across 6 files)

from src.data.market._helpers import determine_market as _determine_market
from src.data.market._helpers import parse_date as _parse_date
from src.data.market._helpers import safe_float as _safe_float


def _normalize_fund_type(raw_type: str) -> str:
    """Normalize akshare fund type labels to canonical DB values.

    akshare returns mixed labels like "混合型-偏股", "股票型",
    "指数型-股票", "ETF", "ETF联接", etc. We map them to the closest
    known category defined in ``FUND_TYPE_MAP``.
    """
    if not raw_type or str(raw_type).lower() in ("nan", "none", ""):
        return "混合型"  # safest default for Chinese funds
    t = str(raw_type).strip()
    # Ordered: check more-specific patterns first
    if "ETF" in t:
        return "ETF"
    if "LOF" in t:
        return "LOF"
    if "QDII" in t:
        return "QDII"
    if "FOF" in t or "基金中基金" in t:
        return "FOF"
    if "指数" in t:
        return "指数型"
    if "股票" in t:
        return "股票型"
    if "混合" in t:
        return "混合型"
    if "债券" in t:
        return "债券型"
    if "货币" in t:
        return "货币型"
    # Keyword match against FUND_TYPE_MAP values
    for key in FUND_TYPE_MAP:
        if key in t:
            return key
    return t  # return as-is if nothing matched (preserve the raw label)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_fund_list(
    client: AKShareClient,
    repo: FundRepo,
    fund_type: str = "all",
) -> int:
    """Fetch all mutual funds and upsert into the ``funds`` table.

    Calls AKShareClient.fund_name_em().

    Parameters
    ----------
    fund_type : str
        If ``"all"`` (default), all fund types are stored.  Otherwise only
        rows whose akshare type label contains this value are kept.

    Returns
    -------
    int
        Number of fund master records inserted or updated.
    """
    try:
        df = client.get_fund_list()
    except Exception as exc:
        logger.error("Failed to call get_fund_list: %s", exc, exc_info=True)
        return 0

    if df is None or df.empty:
        logger.warning("get_fund_list returned an empty DataFrame")
        return 0

    count = 0
    session = repo.session
    try:
        for _, row in df.iterrows():
            code = str(row.get("code", "")).strip()
            name = str(row.get("name", "")).strip()

            if not code or code.lower() in ("nan", "none"):
                continue

            raw_type = str(row.get("fund_type", ""))
            ft = _normalize_fund_type(raw_type)

            # Filter by fund_type if not "all"
            if fund_type != "all" and fund_type not in ft and fund_type not in raw_type:
                continue

            existing = session.get(Fund, code)
            if existing is not None:
                existing.name = name
                existing.fund_type = ft
                existing.updated_at = datetime.now()
            else:
                fund = Fund(
                    code=code,
                    name=name,
                    fund_type=ft,
                    updated_at=datetime.now(),
                )
                session.add(fund)
            count += 1

        session.commit()
        logger.info("fetch_fund_list(fund_type=%r): stored %d funds", fund_type, count)
    except Exception as exc:
        session.rollback()
        logger.error("Error while upserting fund list: %s", exc, exc_info=True)
        return 0

    return count


def fetch_fund_nav(
    client: AKShareClient,
    repo: FundRepo,
    code: str,
) -> int:
    """Fetch full NAV history for a single fund and upsert into ``fund_daily``.

    Calls AKShareClient.fund_open_fund_info_em() with
    ``indicator="单位净值走势"``.

    Parameters
    ----------
    code : str
        Fund code, e.g. ``"000001"``.

    Returns
    -------
    int
        Number of NAV records inserted or updated.
    """
    try:
        df = client.get_fund_nav(code=code)
    except Exception as exc:
        logger.error(
            "get_fund_nav failed for %s: %s", code, exc, exc_info=True,
        )
        return 0

    if df is None or df.empty:
        logger.debug("No NAV data for fund %s", code)
        return 0

    count = 0
    session = repo.session
    try:
        for _, row in df.iterrows():
            try:
                nav_date = _parse_date(row.get("date"))
            except (ValueError, KeyError):
                continue

            # FundDaily primary key is auto-inc "id"; upsert by (code, date)
            existing = session.execute(
                select(FundDaily).where(
                    FundDaily.code == code,
                    FundDaily.date == nav_date,
                )
            ).scalars().first()

            nav = _safe_float(row.get("nav"))
            acc_nav = _safe_float(row.get("acc_nav"))
            daily_return = _safe_float(row.get("daily_return"))

            if existing is not None:
                if nav is not None:
                    existing.nav = nav
                if acc_nav is not None:
                    existing.acc_nav = acc_nav
                if daily_return is not None:
                    existing.daily_return = daily_return
                # Optional additional fields
                existing.total_assets = _safe_float(
                    row.get("total_assets")
                ) or existing.total_assets
                existing.fund_size = _safe_float(
                    row.get("fund_size")
                ) or existing.fund_size
            else:
                record = FundDaily(
                    code=code,
                    date=nav_date,
                    nav=nav,
                    acc_nav=acc_nav,
                    daily_return=daily_return,
                    total_assets=_safe_float(
                        row.get("total_assets")
                    ),
                    fund_size=_safe_float(
                        row.get("fund_size")
                    ),
                )
                session.add(record)
            count += 1

        session.commit()
        logger.debug("fetch_fund_nav(%s): %d records upserted", code, count)
    except Exception as exc:
        session.rollback()
        logger.error(
            "Error upserting fund NAV for %s: %s", code, exc, exc_info=True,
        )
        return 0

    return count
