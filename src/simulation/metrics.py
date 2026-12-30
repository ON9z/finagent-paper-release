"""Performance metrics for trading strategies and portfolios.

Standard quantitative finance metrics:
- Returns: cumulative, annualized
- Risk: volatility, max drawdown, VaR
- Risk-adjusted: Sharpe, Sortino, Calmar
- Trade statistics: win rate, profit factor, avg win/loss
"""

import numpy as np
import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# Trading days per year (Chinese market)
TRADING_DAYS_PER_YEAR = 242


def compute_all_metrics(
    equity_curve: pd.DataFrame,
    trades: pd.DataFrame,
    initial_capital: float = 1_000_000,
    risk_free_rate: float = 0.025,  # 2.5% risk-free rate
) -> dict:
    """Compute comprehensive performance metrics.

    Args:
        equity_curve: DataFrame with columns: date, total_value, daily_return.
        trades: DataFrame with trade records.
        initial_capital: Starting capital.
        risk_free_rate: Annual risk-free rate.

    Returns:
        Dict of all metrics.
    """
    metrics = {}

    if equity_curve.empty:
        return {"total_return_pct": 0.0, "sharpe_ratio": 0.0, "max_drawdown_pct": 0.0}

    values = equity_curve["total_value"].values
    returns = equity_curve["daily_return"].dropna().values

    # 1. Total return
    final_value = values[-1]
    total_return = (final_value / initial_capital) - 1
    metrics["total_return_pct"] = round(total_return * 100, 2)
    metrics["final_value"] = round(final_value, 2)
    metrics["total_pnl"] = round(final_value - initial_capital, 2)

    # 2. Annualized return (CAGR). For short periods (< 1 month), use
    #    simple annualization to avoid exploding from fractional exponents.
    n_days = len(equity_curve)
    years = max(n_days / TRADING_DAYS_PER_YEAR, 1.0 / TRADING_DAYS_PER_YEAR)
    if years > 0 and initial_capital > 0:
        if years >= 1.0 / 12:  # ≥ 1 month: use CAGR
            annual_return = (final_value / initial_capital) ** (1 / years) - 1
        else:
            # Short period: simple annualization (no compounding assumption)
            annual_return = (final_value / initial_capital - 1) / years
    else:
        annual_return = 0.0
    metrics["annual_return_pct"] = round(annual_return * 100, 2)

    # 3. Volatility (annualized)
    if len(returns) > 1:
        daily_vol = np.std(returns, ddof=1)
        annual_vol = daily_vol * np.sqrt(TRADING_DAYS_PER_YEAR)
    else:
        annual_vol = 0.0
    metrics["annual_volatility_pct"] = round(annual_vol * 100, 2)

    # 4. Sharpe ratio
    if annual_vol > 0:
        sharpe = (annual_return - risk_free_rate) / annual_vol
    else:
        sharpe = 0.0
    metrics["sharpe_ratio"] = round(sharpe, 3)

    # 5. Sortino ratio (downside deviation)
    downside_returns = returns[returns < 0]
    if len(downside_returns) > 1:
        downside_vol = np.std(downside_returns, ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR)
        sortino = (annual_return - risk_free_rate) / downside_vol if downside_vol > 0 else 0.0
    else:
        sortino = 0.0
    metrics["sortino_ratio"] = round(sortino, 3)

    # 6. Maximum drawdown
    max_dd, max_dd_days = _compute_max_drawdown(equity_curve)
    metrics["max_drawdown_pct"] = round(max_dd * 100, 2)
    metrics["max_drawdown_days"] = max_dd_days

    # 7. Calmar ratio
    if max_dd > 0:
        calmar = annual_return / max_dd
    else:
        calmar = 0.0
    metrics["calmar_ratio"] = round(calmar, 3)

    # 8. Trade statistics
    trade_metrics = _compute_trade_metrics(trades)
    metrics.update(trade_metrics)

    # 9. Additional metrics
    metrics["trading_days"] = n_days

    # Win days %
    if len(returns) > 0:
        metrics["win_days_pct"] = round((returns > 0).sum() / len(returns) * 100, 1)
    else:
        metrics["win_days_pct"] = 0.0

    # Best/worst day
    if len(returns) > 0:
        metrics["best_day_pct"] = round(np.max(returns) * 100, 2)
        metrics["worst_day_pct"] = round(np.min(returns) * 100, 2)

    return metrics


def _compute_max_drawdown(equity_curve: pd.DataFrame) -> tuple[float, int]:
    """Compute maximum drawdown and duration.

    Returns:
        (max_drawdown_pct, max_drawdown_days)
    """
    values = equity_curve["total_value"].values
    if len(values) < 2:
        return 0.0, 0

    # Running maximum
    running_max = np.maximum.accumulate(values)
    drawdowns = (running_max - values) / running_max
    max_dd = np.max(drawdowns)

    # Duration: longest period under water
    max_dd_days = 0
    current_dd_days = 0
    for i in range(len(values)):
        if values[i] < running_max[i]:
            current_dd_days += 1
            max_dd_days = max(max_dd_days, current_dd_days)
        else:
            current_dd_days = 0

    return float(max_dd), max_dd_days


def _compute_trade_metrics(trades: pd.DataFrame) -> dict:
    """Compute trade-level statistics."""
    if trades.empty:
        return {
            "total_trades": 0, "winning_trades": 0, "losing_trades": 0,
            "win_rate_pct": 0.0, "avg_win": 0.0, "avg_loss": 0.0,
            "profit_factor": 0.0, "avg_holding_days": 0.0,
        }

    total = len(trades)
    sells = trades[trades["direction"] == "SELL"]

    if sells.empty or "realized_pnl" not in sells.columns:
        return {
            "total_trades": total,
            "winning_trades": 0, "losing_trades": 0,
            "win_rate_pct": 0.0, "avg_win": 0.0, "avg_loss": 0.0,
            "profit_factor": 0.0, "avg_holding_days": 0.0,
        }

    # Win/loss
    wins = sells[sells["realized_pnl"] > 0]
    losses = sells[sells["realized_pnl"] <= 0]
    n_wins = len(wins)
    n_losses = len(losses)
    n_sells = len(sells)

    win_rate = (n_wins / n_sells * 100) if n_sells > 0 else 0.0
    avg_win = wins["realized_pnl"].mean() if n_wins > 0 else 0.0
    avg_loss = losses["realized_pnl"].mean() if n_losses > 0 else 0.0

    # Profit factor
    total_wins = wins["realized_pnl"].sum() if n_wins > 0 else 0.0
    total_losses = abs(losses["realized_pnl"].sum()) if n_losses > 0 else 0.0
    profit_factor = (total_wins / total_losses) if total_losses > 0 else 0.0

    # Avg holding days (computed from actual trade pairs)
    avg_holding = 0.0
    if "date" in trades.columns and "symbol" in trades.columns:
        buy_dates = trades[trades["direction"] == "BUY"][["symbol", "date"]].copy()
        sell_dates = sells[["symbol", "date"]].copy()
        if not buy_dates.empty and not sell_dates.empty:
            buy_dates["date"] = pd.to_datetime(buy_dates["date"])
            sell_dates["date"] = pd.to_datetime(sell_dates["date"])
            holdings = []
            for sym in sell_dates["symbol"].unique():
                sym_buys = buy_dates[buy_dates["symbol"] == sym].sort_values("date")
                sym_sells = sell_dates[sell_dates["symbol"] == sym].sort_values("date")
                # FIFO: match earliest buys to earliest sells
                for _, sell_row in sym_sells.iterrows():
                    if not sym_buys.empty:
                        buy_row = sym_buys.iloc[0]
                        days = (sell_row["date"] - buy_row["date"]).days
                        holdings.append(max(1, days))
                        sym_buys = sym_buys.iloc[1:]
            if holdings:
                avg_holding = sum(holdings) / len(holdings)

    return {
        "total_trades": total,
        "winning_trades": n_wins,
        "losing_trades": n_losses,
        "win_rate_pct": round(win_rate, 1),
        "avg_win": round(avg_win, 2),
        "avg_loss": round(avg_loss, 2),
        "profit_factor": round(profit_factor, 3),
        "avg_holding_days": round(avg_holding, 1),
    }


def compute_rolling_metrics(
    equity_curve: pd.DataFrame,
    window: int = 60,
) -> pd.DataFrame:
    """Compute rolling performance metrics.

    Args:
        equity_curve: Daily equity values.
        window: Rolling window in trading days.

    Returns:
        DataFrame with rolling Sharpe, volatility, and return.
    """
    df = equity_curve.copy()
    df["rolling_return"] = df["total_value"].pct_change(window) * 100
    df["rolling_vol"] = df["daily_return"].rolling(window).std() * np.sqrt(TRADING_DAYS_PER_YEAR)
    df["rolling_sharpe"] = (
        df["rolling_return"] / 100 / df["rolling_vol"].replace(0, np.nan)
    )
    return df
