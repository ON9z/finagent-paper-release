"""Function-calling tool: query portfolio status."""

from datetime import date, timedelta
from typing import Optional


def get_portfolio_status() -> dict:
    """Get current paper portfolio status.

    Returns:
        {
            "total_value": float,
            "cash": float,
            "positions_value": float,
            "return_pct": float,
            "num_positions": int,
            "positions": [...],
        }
    """
    from src.data.storage.repositories import PortfolioRepo

    with PortfolioRepo() as repo:
        portfolio = repo.get_active()
        if not portfolio:
            return {"error": "No active portfolio", "total_value": 0}

        positions = repo.get_positions(portfolio.id)

    total_mv = sum((p.market_value or 0) for p in positions)
    total_value = portfolio.cash + total_mv
    return_pct = (total_value / portfolio.initial_capital - 1) * 100

    pos_list = []
    for p in positions:
        if p.total_qty > 0:
            pos_list.append({
                "symbol": p.symbol,
                "quantity": p.total_qty,
                "available": p.available_qty,
                "avg_cost": round(p.avg_cost, 2) if p.avg_cost else 0,
                "current_price": round(p.current_price, 2) if p.current_price else 0,
                "market_value": round(p.market_value, 2) if p.market_value else 0,
                "pnl_pct": round(
                    (p.unrealized_pnl or 0) / (p.avg_cost * p.total_qty) * 100, 1
                ) if p.avg_cost and p.total_qty else 0,
            })

    return {
        "name": portfolio.name,
        "total_value": round(total_value, 2),
        "cash": round(portfolio.cash, 2),
        "positions_value": round(total_mv, 2),
        "return_pct": round(return_pct, 2),
        "num_positions": len(pos_list),
        "positions": pos_list,
    }


def get_portfolio_history(days: int = 30) -> list[dict]:
    """Get portfolio equity curve.

    Args:
        days: Lookback days.

    Returns:
        List of {date, total_value, daily_return} dicts.
    """
    from src.data.storage.repositories import PortfolioRepo

    with PortfolioRepo() as repo:
        portfolio = repo.get_active()
        if not portfolio:
            return []

        end = date.today()
        start = end - timedelta(days=days)
        snapshots = repo.get_snapshots(portfolio.id, start, end)

    return [
        {
            "date": str(s.date),
            "total_value": round(s.total_value, 2),
            "daily_return": round(s.daily_return or 0, 4),
        }
        for s in snapshots
    ]
