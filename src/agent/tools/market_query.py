"""Function-calling tool: query market data."""

from datetime import date, timedelta
from typing import Optional


def query_market_data(
    symbol: str,
    days: int = 60,
    end_date: Optional[date] = None,
) -> dict:
    """Query historical market data for a stock.

    Args:
        symbol: Stock code (e.g., '000001').
        days: Number of trading days to look back.
        end_date: End date (default: today).

    Returns:
        {
            "symbol": str,
            "data": [...],       # Daily OHLCV records
            "latest_price": float,
            "change_5d": float,
            "change_20d": float,
        }
    """
    from src.data.storage.repositories import StockRepo

    if end_date is None:
        end_date = date.today()
    start_date = end_date - timedelta(days=days * 2)  # Extra buffer for non-trading days

    with StockRepo() as repo:
        stock = repo.get_by_code(symbol)
        daily = repo.get_daily(symbol, start_date, end_date)

    if not daily:
        return {"symbol": symbol, "data": [], "error": "No data found"}

    records = []
    for d in daily[-days:]:
        records.append({
            "date": str(d.date),
            "open": d.open,
            "high": d.high,
            "low": d.low,
            "close": d.close,
            "volume": d.volume,
            "change_pct": d.change_pct,
        })

    latest_price = records[-1]["close"] if records else 0
    change_5d = None
    change_20d = None
    if len(records) >= 5:
        change_5d = (records[-1]["close"] / records[-5]["close"] - 1) * 100
    if len(records) >= 20:
        change_20d = (records[-1]["close"] / records[-20]["close"] - 1) * 100

    return {
        "symbol": symbol,
        "name": stock.name if stock else "",
        "latest_price": latest_price,
        "change_5d": round(change_5d, 2) if change_5d else None,
        "change_20d": round(change_20d, 2) if change_20d else None,
        "data": records,
    }


def query_index_data(
    index_code: str = "000300",
    days: int = 20,
) -> dict:
    """Query recent index performance.

    Args:
        index_code: Index code (default: 000300 for CSI 300).
        days: Lookback days.

    Returns:
        Index summary with recent performance.
    """
    from src.data.storage.repositories import IndexRepo

    end_date = date.today()
    start_date = end_date - timedelta(days=days * 2)

    with IndexRepo() as repo:
        daily = repo.get_daily(index_code, start_date, end_date)

    if not daily:
        return {"index_code": index_code, "error": "No data"}

    records = [{"date": str(d.date), "close": d.close,
                "change_pct": d.change_pct} for d in daily[-days:]]

    return {
        "index_code": index_code,
        "latest": records[-1]["close"] if records else 0,
        "data": records,
    }
