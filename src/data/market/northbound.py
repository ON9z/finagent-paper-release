"""Northbound capital flow fetcher.

Fetches daily northbound (Stock Connect) net-fund-flow aggregates and per-stock
holdings via AKShareClient, storing into NorthboundFlow / NorthboundStock ORM
models via NorthboundRepo.
"""

import logging
import math
from datetime import date, datetime
from typing import Optional

from sqlalchemy import select

from src.data.sources.akshare_client import AKShareClient
from src.data.storage.models import NorthboundFlow, NorthboundStock
from src.data.storage.repositories import NorthboundRepo

logger = logging.getLogger(__name__)

# Helpers — imported from shared module (was duplicated across 6 files)

from src.data.market._helpers import determine_market as _determine_market
from src.data.market._helpers import parse_date as _parse_date
from src.data.market._helpers import safe_float as _safe_float

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_northbound_flow(
    client: AKShareClient,
    repo: NorthboundRepo,
    start_date: str,
    end_date: str,
) -> int:
    """Fetch daily northbound net capital flow and upsert into ``northbound_flow``.

    Calls AKShareClient.stock_hsgt_hist_em(symbol="北上") to obtain a
    historical series covering [*start_date*, *end_date*].

    Parameters
    ----------
    start_date : str
        Start date in YYYYMMDD format.
    end_date : str
        End date in YYYYMMDD format.

    Returns
    -------
    int
        Number of northbound flow records inserted or updated.
    """
    try:
        df = client.get_northbound_flow(start_date=start_date, end_date=end_date)
    except Exception as exc:
        logger.error(
            "get_northbound_flow failed for northbound flow: %s", exc, exc_info=True,
        )
        return 0

    if df is None or df.empty:
        logger.warning("get_northbound_flow returned empty DataFrame")
        return 0

    count = 0
    session = repo.session
    try:
        for _, row in df.iterrows():
            try:
                trade_date = _parse_date(row.get("date"))
            except (ValueError, KeyError):
                continue

            # Filter by date range
            try:
                d_start = _parse_date(start_date)
                d_end = _parse_date(end_date)
            except ValueError:
                d_start = date(2000, 1, 1)
                d_end = date(2099, 12, 31)

            if trade_date < d_start or trade_date > d_end:
                continue

            # NorthboundFlow PK is auto-inc "id", unique on "date"
            existing = session.execute(
                select(NorthboundFlow).where(NorthboundFlow.date == trade_date)
            ).scalars().first()

            # quota_balance/sh_net/sz_net 三列不在 get_northbound_flow 的输出里 —— 它只返回
            # 北向汇总 5 列(date/net_flow/buy_amount/sell_amount/cumulative), 故这三列在此恒为
            # None(row.get 读不存在的列)。母表的沪/深分项与额度余额由 backfill_northbound.py
            # 一次性回补(分别调 stock_hsgt_hist_em("沪股通"/"深股通")), 本路径不重复拉取。
            # _update_if_valid 遇 None 跳过 → 存量回补值被保留、不被 None 覆盖; 新日期(2024-08
            # 交易所停止披露北向净买额后)本就不该有值。无消费方读这三列(northbound_analyzer
            # 只用 net_flow_rmb/buy_amount/sell_amount/cumulative), 故仅诚实标注 None 来源。
            if existing is not None:
                # Only update fields with valid (non-None) values
                def _update_if_valid(attr, val):
                    if val is not None:
                        setattr(existing, attr, val)
                _update_if_valid("net_flow_rmb", _safe_float(row.get("net_flow")))
                _update_if_valid("buy_amount", _safe_float(row.get("buy_amount")))
                _update_if_valid("sell_amount", _safe_float(row.get("sell_amount")))
                _update_if_valid("cumulative", _safe_float(row.get("cumulative")))
                _update_if_valid("quota_balance", _safe_float(row.get("quota_balance")))
                _update_if_valid("sh_net", _safe_float(row.get("sh_net")))
                _update_if_valid("sz_net", _safe_float(row.get("sz_net")))
                existing.created_at = datetime.now()
            else:
                record = NorthboundFlow(
                    date=trade_date,
                    net_flow_rmb=_safe_float(row.get("net_flow")),
                    buy_amount=_safe_float(row.get("buy_amount")),
                    sell_amount=_safe_float(row.get("sell_amount")),
                    cumulative=_safe_float(row.get("cumulative")),
                    quota_balance=_safe_float(row.get("quota_balance")),
                    sh_net=_safe_float(row.get("sh_net")),
                    sz_net=_safe_float(row.get("sz_net")),
                    created_at=datetime.now(),
                )
                session.add(record)
            count += 1

        session.commit()
        logger.info(
            "fetch_northbound_flow(%s, %s): %d records upserted",
            start_date, end_date, count,
        )
    except Exception as exc:
        session.rollback()
        logger.error(
            "Error upserting northbound flow: %s", exc, exc_info=True,
        )
        return 0

    return count


def fetch_northbound_stocks(
    client: AKShareClient,
    repo: NorthboundRepo,
    trade_date: str,
) -> int:
    """Fetch top stocks with northbound capital flow for a single date.

    Calls AKShareClient.stock_hsgt_individual_north_stock_detail_em() for
    both Shanghai (market="沪股通") and Shenzhen (market="深股通") markets.

    Parameters
    ----------
    trade_date : str
        Trading date in YYYYMMDD format.

    Returns
    -------
    int
        Number of per-stock records inserted or updated.
    """
    try:
        d = _parse_date(trade_date)
    except ValueError as exc:
        logger.error("Invalid date %r: %s", trade_date, exc)
        return 0

    total = 0
    session = repo.session

    try:
        df = client.get_northbound_stocks(date=trade_date)
    except Exception as exc:
        logger.error(
            "get_northbound_stocks failed for date=%s: %s",
            trade_date, exc, exc_info=True,
        )
        return 0

    if df is None or df.empty:
        logger.debug("No northbound stock detail for date=%s", trade_date)
        return 0

    try:
        for _, row in df.iterrows():
            code = str(row.get("stock_code", "")).strip()
            if not code or code.lower() in ("nan", "none"):
                continue

            name = str(row.get("stock_name", "")).strip()

            # NorthboundStock PK is auto-inc "id"; unique on (date, code)
            existing = session.execute(
                select(NorthboundStock).where(
                    NorthboundStock.date == d,
                    NorthboundStock.code == code,
                )
            ).scalars().first()

            net_flow = _safe_float(row.get("net_flow"))
            hold_shares = _safe_float(row.get("hold_shares"))
            hold_ratio = _safe_float(row.get("hold_pct"))
            change_ratio = _safe_float(row.get("change_ratio"))

            if existing is not None:
                if name:
                    existing.name = name
                existing.net_flow = net_flow
                existing.hold_shares = hold_shares
                existing.hold_ratio = hold_ratio
                existing.change_ratio = change_ratio
            else:
                record = NorthboundStock(
                    date=d,
                    code=code,
                    name=name or None,
                    net_flow=net_flow,
                    hold_shares=hold_shares,
                    hold_ratio=hold_ratio,
                    change_ratio=change_ratio,
                )
                session.add(record)
            total += 1

        session.commit()
    except Exception as exc:
        session.rollback()
        logger.error(
            "Error processing northbound stocks for date=%s: %s",
            trade_date, exc, exc_info=True,
        )
        return 0

    logger.info("fetch_northbound_stocks(%s): %d records upserted", trade_date, total)
    return total
