"""Vectorized backtesting engine for A-share trading strategies.

Walks through historical data day by day, generating signals,
simulating trades with realistic constraints, and computing metrics.
"""

from datetime import date, datetime, timedelta
from typing import Callable, Optional

import numpy as np
import pandas as pd

from src.simulation.constraints import (
    check_price_limit, check_circuit_breaker, check_board_lot,
)
from src.simulation.fee_calculator import calculate_total_fee
from src.simulation.matching import (
    apply_slippage, compute_buy_avg_cost, compute_realized_pnl,
)
from src.simulation.metrics import compute_all_metrics
from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class Backtester:
    """Vectorized backtesting engine.

    Usage:
        bt = Backtester(initial_capital=1_000_000)
        bt.load_data(price_data)
        result = bt.run(strategy_func, start_date, end_date)
    """

    def __init__(
        self,
        initial_capital: float = 1_000_000,
        commission_rate: float = 0.00025,
        min_commission: float = 5.0,
        stamp_tax_rate: float = 0.0005,
        transfer_fee_rate: float = 0.00001,
        benchmark_col: str = "benchmark_return",
        slippage_penalty: float = 0.002,
    ):
        self.initial_capital = initial_capital
        self.commission_rate = commission_rate
        self.min_commission = min_commission
        self.stamp_tax_rate = stamp_tax_rate
        self.transfer_fee_rate = transfer_fee_rate
        self.benchmark_col = benchmark_col
        self.slippage_penalty = slippage_penalty  # 与实盘 PaperBroker 的 devil slippage 对齐
        self._data: Optional[pd.DataFrame] = None
        self._results: Optional[dict] = None

    def load_data(self, data: pd.DataFrame):
        """Load price data for backtesting.

        Expected columns per row: date, symbol, open, high, low, close,
        pre_close, volume, change_pct, limit_up, limit_down, is_st

        Multiple symbols per date are supported (panel data).
        """
        required = ["date", "symbol", "open", "close", "pre_close"]
        missing = [c for c in required if c not in data.columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")

        self._data = data.sort_values(["date", "symbol"]).copy()
        logger.info("Backtester data loaded", rows=len(self._data),
                    symbols=self._data["symbol"].nunique())

    def run(
        self,
        strategy_func: Callable[[pd.DataFrame, date], list[dict]],
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> dict:
        """Run backtest over a date range.

        Uses previous day's data for signals, executes at current day's close.
        This eliminates look-ahead bias: the strategy cannot "see" today's close
        before deciding to trade.

        Args:
            strategy_func: Callable that takes (previous_day_data, current_date)
                          and returns list of signal dicts:
                          [{"symbol": str, "direction": "BUY"/"SELL",
                            "quantity": int, "confidence": float}, ...]
            start_date: Backtest start date (default: earliest in data).
            end_date: Backtest end date (default: latest in data).

        Returns:
            {
                "metrics": {...},          # Performance metrics
                "equity_curve": DataFrame,  # Daily equity
                "trades": DataFrame,        # All trades
                "signals": DataFrame,       # All signals
            }
        """
        if self._data is None:
            raise ValueError("No data loaded. Call load_data() first.")

        df = self._data.copy()
        dates = sorted(df["date"].unique())

        if start_date:
            dates = [d for d in dates if d >= start_date]
        if end_date:
            dates = [d for d in dates if d <= end_date]

        if len(dates) < 2:
            raise ValueError("Insufficient data for backtesting")

        # Initialize state
        cash = self.initial_capital
        positions: dict[str, dict] = {}  # symbol -> {qty, available_qty, avg_cost}
        equity_curve = []
        all_trades = []
        all_signals = []

        prev_date = dates[0]
        prev_data = df[df["date"] == prev_date]  # Day 1 data for initial signal gen
        # Initialize: day-0 equity = initial capital (no positions yet)
        prev_total_value = self.initial_capital

        for i, current_date in enumerate(dates[1:], 1):  # Start from day 2
            day_data = df[df["date"] == current_date]

            # Update positions to mark-to-market using today's close
            total_position_value = 0.0
            for symbol, pos in positions.items():
                symbol_data = day_data[day_data["symbol"] == symbol]
                if not symbol_data.empty:
                    current_price = symbol_data.iloc[0]["close"]
                    pos["market_value"] = pos["qty"] * current_price
                    pos["current_price"] = current_price
                    total_position_value += pos["market_value"]

                    # T+1: make yesterday's buys available today
                    if pos.get("pending_qty", 0) > 0:
                        pos["available_qty"] += pos["pending_qty"]
                        pos["pending_qty"] = 0

            # Snapshot value BEFORE today's trades (includes today's market move)
            today_value_before_trades = cash + total_position_value

            # Generate signals from PREVIOUS day's data (no look-ahead)
            signals = strategy_func(prev_data, current_date)
            for sig in signals:
                sig["date"] = current_date
            all_signals.extend(signals)

            # Execute signals at today's CLOSE price (realistic end-of-day fill)
            for signal in signals:
                symbol = signal["symbol"]
                direction = signal["direction"]
                qty = signal.get("quantity", 0)

                # Validate quantity (symbol-aware board lot)
                valid, adjusted = check_board_lot(qty, symbol=symbol)
                if not valid:
                    continue
                qty = adjusted

                symbol_data = day_data[day_data["symbol"] == symbol]
                if symbol_data.empty:
                    continue

                row = symbol_data.iloc[0]
                fill_price = row["close"]  # Execute at close — no look-ahead
                # 应用滑点(与实盘 PaperBroker 一致): BUY 加价、SELL 减价, 让回测结果可比
                fill_price = apply_slippage(fill_price, direction, self.slippage_penalty)

                # Price limit check — only when limit data is present
                limit_up = row.get("limit_up")
                limit_down = row.get("limit_down")
                # Fallback: compute price limits from pre_close when not in data
                if limit_up is None or limit_down is None:
                    pre_close = row.get("pre_close")
                    market = "SH" if symbol[0] in ("6", "5") else "SZ"
                    is_st = int(row.get("is_st", 0))
                    if pre_close and pre_close > 0:
                        limit_info = check_price_limit(symbol, fill_price, pre_close, market, is_st)
                        limit_up = limit_info["limit_up_price"]
                        limit_down = limit_info["limit_down_price"]
                if limit_up is not None and limit_down is not None:
                    # ⭐ 2026-09-30（账本 `128`）：原为容差式（「恰好等于」语义）⇒ 越过涨跌停即放行；
                    #   ⭐ 改成与 `constraints.check_price_limit` 同口径 ✓
                    is_lu = fill_price >= limit_up
                    is_ld = fill_price <= limit_down
                    allowed, _ = check_circuit_breaker(is_lu, is_ld, direction)
                    if not allowed:
                        continue

                # ST check
                if row.get("is_st", 0) > 0:
                    continue

                amount = fill_price * qty
                fees = calculate_total_fee(
                    amount, symbol, direction,
                    self.commission_rate, self.stamp_tax_rate,
                    self.transfer_fee_rate, self.min_commission,
                )
                total_cost = amount + fees["total"]

                if direction == "BUY":
                    if cash >= total_cost:
                        cash -= total_cost
                        if symbol not in positions:
                            positions[symbol] = {
                                "qty": 0, "available_qty": 0,
                                "pending_qty": 0, "avg_cost": 0.0,
                            }
                        pos = positions[symbol]
                        # Recalculate avg cost (include buy-side fees: commission + transfer_fee)
                        old_qty = pos["qty"]
                        old_cost = pos["avg_cost"]
                        pos["qty"] += qty
                        pos["pending_qty"] += qty  # Will be available next day (T+1)
                        pos["avg_cost"] = compute_buy_avg_cost(
                            old_qty, old_cost, qty, amount,
                            fees["commission"], fees["transfer_fee"])
                        # Set current price for same-day equity snapshot
                        pos["current_price"] = fill_price
                        pos["market_value"] = pos["qty"] * fill_price

                        all_trades.append({
                            "date": current_date, "symbol": symbol,
                            "direction": "BUY", "quantity": qty,
                            "price": fill_price, "amount": amount,
                            "commission": fees["commission"],
                            "stamp_tax": fees["stamp_tax"],
                            "transfer_fee": fees["transfer_fee"],
                            "total_cost": total_cost,
                        })

                elif direction == "SELL":
                    pos = positions.get(symbol)
                    if pos and pos.get("available_qty", 0) >= qty:
                        sell_amount = fill_price * qty
                        sell_fees = calculate_total_fee(
                            sell_amount, symbol, direction,
                            self.commission_rate, self.stamp_tax_rate,
                            self.transfer_fee_rate, self.min_commission,
                        )
                        cash += sell_amount - sell_fees["total"]

                        # Calculate realized P&L
                        realized_pnl = compute_realized_pnl(
                            sell_amount, sell_fees["total"], qty, pos["avg_cost"])

                        pos["qty"] -= qty
                        pos["available_qty"] -= qty
                        if pos["qty"] <= 0:
                            del positions[symbol]

                        all_trades.append({
                            "date": current_date, "symbol": symbol,
                            "direction": "SELL", "quantity": qty,
                            "price": fill_price, "amount": sell_amount,
                            "commission": sell_fees["commission"],
                            "stamp_tax": sell_fees["stamp_tax"],
                            "transfer_fee": sell_fees["transfer_fee"],
                            "net_proceeds": sell_amount - sell_fees["total"],
                            "realized_pnl": realized_pnl,
                        })

            # End of day: record equity
            position_value = sum(
                p.get("market_value", p["qty"] * p.get("current_price", 0))
                for p in positions.values()
            )
            day_end_value = cash + position_value
            # Daily return: day_end vs previous day's end (correct benchmark)
            daily_ret = (day_end_value / prev_total_value - 1) if prev_total_value > 0 else 0.0
            equity_curve.append({
                "date": current_date,
                "cash": cash,
                "position_value": position_value,
                "total_value": day_end_value,
                "daily_return": daily_ret,
            })
            prev_total_value = day_end_value
            prev_date = current_date
            prev_data = day_data  # Carry forward for next day's signal generation

        # Build results
        equity_df = pd.DataFrame(equity_curve)
        trades_df = pd.DataFrame(all_trades) if all_trades else pd.DataFrame()
        signals_df = pd.DataFrame(all_signals) if all_signals else pd.DataFrame()

        # Cumulative returns
        if not equity_df.empty:
            equity_df["cumulative_return"] = (
                equity_df["total_value"] / self.initial_capital - 1
            )

        # Compute metrics
        metrics = compute_all_metrics(equity_df, trades_df, self.initial_capital)

        self._results = {
            "metrics": metrics,
            "equity_curve": equity_df,
            "trades": trades_df,
            "signals": signals_df,
        }

        logger.info("Backtest complete",
                    total_return=f"{metrics.get('total_return_pct', 0):.2f}%",
                    sharpe=metrics.get("sharpe_ratio", 0),
                    trades=len(trades_df))

        return self._results
