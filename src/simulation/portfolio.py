"""Paper trading portfolio manager.

Provides a ``PaperPortfolio`` class that simulates a brokerage account for
A-share stocks.  It manages cash, positions, order/trade recording, and daily
performance snapshots backed by the SQLAlchemy models:

- ``SimPortfolio``  -- portfolio master record
- ``SimPosition``   -- individual holding
- ``SimOrder``      -- order audit trail
- ``SimTrade``      -- fill / execution record
- ``SimDailySnapshot`` -- end-of-day NAV snapshot

Typical usage::

    portfolio = PaperPortfolio(name="strategy_v1", initial_capital=500_000)
    portfolio.execute_buy("600519", "贵州茅台", price=1800.0, quantity=100, date=date.today())
    portfolio.update_all_prices({"600519": 1820.0})
    print(portfolio.total_value)
    portfolio.take_snapshot(date.today())
    portfolio.close()
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Optional

from sqlalchemy.orm import Session

from src.data.storage.database import get_session
from src.data.storage.models import (
    SimPortfolio,
    SimPosition,
    SimOrder,
    SimTrade,
    SimDailySnapshot,
)
from src.data.storage.repositories import PortfolioRepo, OrderRepo
from src.simulation.fee_calculator import (
    calculate_total_fee,
    DEFAULT_COMMISSION_RATE,
    DEFAULT_MIN_COMMISSION,
    DEFAULT_STAMP_TAX_RATE,
    DEFAULT_TRANSFER_FEE_RATE,
)
from src.simulation.matching import compute_buy_avg_cost, compute_realized_pnl

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# PaperPortfolio
# ---------------------------------------------------------------------------

class PaperPortfolio:
    """Manages a simulated portfolio with positions, cash, and P&L tracking.

    The portfolio is persisted to the database via the ORM models.  All
    mutating operations (buy, sell, snapshot) commit immediately so that
    concurrent or resumed sessions see consistent state.

    Parameters
    ----------
    portfolio_id:
        If given, load that specific portfolio.  Otherwise load the currently
        active portfolio or create a new one.
    name:
        Display name (used only when creating a new portfolio).
    initial_capital:
        Starting cash in CNY (used only when creating a new portfolio).
    db_path:
        Override the SQLite database file used by the ``use_sqlite3`` path.
        Defaults to the production ``market_data.db``.  The replay engine passes
        a dedicated ``replay.db`` here so simulated trading state never touches
        the real paper-trading accounts (缺陷 5 隔离).
    """

    def __init__(
        self,
        portfolio_id: Optional[int] = None,
        name: str = "default",
        initial_capital: float = 1_000_000,
        use_sqlite3: bool = False,
        db_path: Optional[str] = None,
    ):
        self._use_sqlite3 = use_sqlite3
        if use_sqlite3:
            import sqlite3 as _sql
            _db = db_path or r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
            self._conn = _sql.connect(_db, check_same_thread=False, timeout=5)
            self._conn.row_factory = _sql.Row
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA busy_timeout=5000")
            self._pf_name = name
            row = self._conn.execute(
                "SELECT id, name, cash, initial_capital FROM sim_portfolios WHERE name=?",
                (name,)).fetchone()
            if row:
                self._pf_id = row["id"]; self._pf_cash = row["cash"]
                self._pf_initial = row["initial_capital"]
            else:
                # commission_rate/min_commission/stamp_tax_rate/is_active 在 DDL 中
                # 是 NOT NULL 且无 server_default(只有 ORM 的 Python 端 default),
                # 裸 SQL INSERT 必须显式给值, 否则新账户(如 replay 隔离账户)创建时
                # 会撞 NOT NULL constraint。取值与 fee_calculator 默认一致。
                self._conn.execute(
                    "INSERT INTO sim_portfolios(name,cash,initial_capital,"
                    "commission_rate,min_commission,stamp_tax_rate,is_active) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (name, initial_capital, initial_capital,
                     DEFAULT_COMMISSION_RATE, DEFAULT_MIN_COMMISSION,
                     DEFAULT_STAMP_TAX_RATE, 1))
                self._conn.commit()
                self._pf_id = self._conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                self._pf_cash = initial_capital; self._pf_initial = initial_capital
            # 昨日锚点: 取「今天之前最近一个交易日」的快照 total_value, 而非 initial_capital。
            # 此前用 initial_capital → daily_pnl = total - 初始本金 = 累计盈亏(错);
            # 且盘中多次 take_snapshot 后 _yesterday_value 被污染为当日值 → daily_pnl 卡0。
            self._yesterday_value = self._pf_initial
            try:
                from datetime import date as _date
                row = self._conn.execute(
                    "SELECT total_value FROM sim_daily_snapshots "
                    "WHERE portfolio_id=? AND date < ? ORDER BY date DESC LIMIT 1",
                    (self._pf_id, str(_date.today()))).fetchone()
                if row and row["total_value"] is not None:
                    self._yesterday_value = float(row["total_value"])
            except Exception:
                pass
            return
        # --- Session & repos ---------------------------------------------------
        self._session: Session = get_session()
        self._portfolio_repo = PortfolioRepo(session=self._session)
        self._order_repo = OrderRepo(session=self._session)

        # --- Load or create portfolio ------------------------------------------
        if portfolio_id is not None:
            self._portfolio: SimPortfolio = self._session.get(SimPortfolio, portfolio_id)
            if self._portfolio is None:
                self._session.close()
                raise ValueError(f"Portfolio with id={portfolio_id} not found")
        else:
            # Try to find by name first, fall back to active
            from sqlalchemy import select as sa_select
            p = self._session.execute(
                sa_select(SimPortfolio).where(SimPortfolio.name == name)
            ).scalars().first()
            if p is not None:
                self._portfolio = p
            else:
                active = self._portfolio_repo.get_active()
                if active is not None:
                    self._portfolio = active
                else:
                    self._portfolio = self._portfolio_repo.create_portfolio(
                    name=name, initial_capital=initial_capital
                )

        self._portfolio_id: int = self._portfolio.id

        # Transfer-fee rate is not a column on SimPortfolio; store locally.
        self._transfer_fee_rate: float = DEFAULT_TRANSFER_FEE_RATE

        # Yesterday's total value for daily P&L computation.
        # Loaded from the most recent snapshot; falls back to initial_capital.
        self._yesterday_value: float = self._load_yesterday_value()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _load_yesterday_value(self) -> float:
        """Return the total_value of the most recent snapshot *before today*,
        or ``initial_capital`` if no snapshots exist yet.

        此前按绝对最新快照取值: 若当日已写过快照(盘中多次 take_snapshot),
        会取到「今日」自己的 total_value → daily_pnl = today - today = 0。
        改为只取 date < today 的前一交易日收盘锚点。
        """
        from sqlalchemy import desc

        stmt = (
            self._session.query(SimDailySnapshot)
            .where(SimDailySnapshot.portfolio_id == self._portfolio_id)
            .where(SimDailySnapshot.date < date.today())
            .order_by(desc(SimDailySnapshot.date))
            .limit(1)
        )
        latest: Optional[SimDailySnapshot] = stmt.first()
        if latest is not None:
            return latest.total_value
        return float(self._portfolio.initial_capital)

    def _refresh_portfolio(self) -> None:
        """Re-read the portfolio row from the database."""
        self._session.refresh(self._portfolio)

    def _flush(self) -> None:
        """Flush pending SQL to the database (without committing)."""
        self._session.flush()

    def _commit(self) -> None:
        """Commit the current transaction."""
        self._session.commit()

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def portfolio_id(self) -> int:
        if self._use_sqlite3: return self._pf_id
        return self._portfolio_id

    @property
    def cash(self) -> float:
        if self._use_sqlite3:
            row = self._conn.execute("SELECT cash FROM sim_portfolios WHERE id=?",(self._pf_id,)).fetchone()
            return float(row["cash"])
        self._refresh_portfolio()
        return float(self._portfolio.cash)

    @property
    def initial_capital(self) -> float:
        if self._use_sqlite3: return float(self._pf_initial)
        return float(self._portfolio.initial_capital)

    @property
    def positions_value(self) -> float:
        if self._use_sqlite3:
            row = self._conn.execute(
                "SELECT COALESCE(SUM(total_qty*COALESCE(current_price,avg_cost,0)),0) FROM sim_positions WHERE portfolio_id=? AND total_qty>0",
                (self._pf_id,)).fetchone()
            return round(float(row[0]), 2)
        total = 0.0
        for pos in self.get_all_positions():
            if pos.total_qty and pos.total_qty > 0 and pos.current_price:
                total += float(pos.total_qty) * float(pos.current_price)
        return round(total, 2)

    @property
    def total_value(self) -> float:
        if self._use_sqlite3: return round(self.cash + self.positions_value, 2)
        return round(self.cash + self.positions_value, 2)

    @property
    def daily_pnl(self) -> float:
        """Today's P&L = current total value - yesterday's closing value."""
        return round(self.total_value - self._yesterday_value, 2)

    @property
    def cumulative_return(self) -> float:
        """Cumulative return since inception (fraction)."""
        initial = self.initial_capital
        if initial <= 0:
            return 0.0
        return round(self.total_value / initial - 1.0, 6)

    # ------------------------------------------------------------------
    # Position access
    # ------------------------------------------------------------------

    def get_position(self, symbol: str) -> Optional[object]:
        if self._use_sqlite3:
            from types import SimpleNamespace
            row = self._conn.execute(
                "SELECT * FROM sim_positions WHERE portfolio_id=? AND symbol=?",
                (self._pf_id, symbol)).fetchone()
            return SimpleNamespace(**dict(row)) if row else None
        return self._portfolio_repo.get_position(self._portfolio_id, symbol)

    def get_all_positions(self) -> list:
        if self._use_sqlite3:
            rows = self._conn.execute("SELECT * FROM sim_positions WHERE portfolio_id=?",(self._pf_id,)).fetchall()
            return [dict(r) for r in rows]
        return self._portfolio_repo.get_positions(self._portfolio_id)

    def get_active_positions(self) -> list:
        if self._use_sqlite3:
            from types import SimpleNamespace
            rows = self._conn.execute(
                "SELECT * FROM sim_positions WHERE portfolio_id=? AND total_qty>0",(self._pf_id,)).fetchall()
            return [SimpleNamespace(**dict(r)) for r in rows]
        return [p for p in self.get_all_positions() if (p.total_qty or 0) > 0]

    # ------------------------------------------------------------------
    # Mark-to-market
    # ------------------------------------------------------------------

    def update_price(self, symbol: str, price: float) -> None:
        """Mark-to-market a single position.

        Updates ``current_price``, ``market_value``, and ``unrealized_pnl``
        for the position.  If no position exists for *symbol* this is a no-op.

        Args:
            symbol: Stock code.
            price: Latest market price per share.
        """
        pos = self.get_position(symbol)
        if pos is None or (pos.total_qty or 0) <= 0:
            return

        pos.current_price = price
        pos.market_value = round(float(pos.total_qty) * price, 2)
        pos.unrealized_pnl = round(
            float(pos.market_value) - (float(pos.total_qty) * float(pos.avg_cost)), 2
        )
        self._commit()

    def update_all_prices(self, price_map: dict[str, float]) -> None:
        """Batch mark-to-market for multiple symbols.

        Args:
            price_map: Mapping ``{symbol: latest_price}``.
        """
        for symbol, price in price_map.items():
            pos = self.get_position(symbol)
            if pos is None or (pos.total_qty or 0) <= 0:
                continue
            pos.current_price = price
            pos.market_value = round(float(pos.total_qty) * price, 2)
            pos.unrealized_pnl = round(
                float(pos.market_value) - (float(pos.total_qty) * float(pos.avg_cost)), 2
            )
        self._commit()

    # ------------------------------------------------------------------
    # Pre-trade checks
    # ------------------------------------------------------------------

    def can_buy(self, symbol: str, price: float, quantity: int) -> tuple[bool, str]:
        """Check whether the portfolio has enough cash to buy.

        Considers the estimated total cost (gross amount + fees).

        Args:
            symbol: Stock code.
            price: Intended buy price per share.
            quantity: Number of shares.

        Returns:
            ``(allowed, reason)`` tuple.
        """
        if quantity <= 0:
            return False, f"Quantity must be positive, got {quantity}"

        gross_amount = price * quantity
        fees = calculate_total_fee(
            gross_amount,
            symbol,
            "BUY",
            commission_rate=float(self._portfolio.commission_rate),
            stamp_tax_rate=float(self._portfolio.stamp_tax_rate),
            transfer_fee_rate=self._transfer_fee_rate,
            min_commission=float(self._portfolio.min_commission),
        )
        total_cost = round(gross_amount + fees["total"], 2)

        if self.cash < total_cost:
            return False, (
                f"Insufficient cash: need {total_cost:.2f} CNY "
                f"(amount={gross_amount:.2f}, fees={fees['total']:.2f}), "
                f"have {self.cash:.2f} CNY"
            )
        return True, ""

    def can_sell(self, symbol: str, quantity: int) -> tuple[bool, str]:
        """Check whether the portfolio holds enough *available* shares to sell.

        Args:
            symbol: Stock code.
            quantity: Number of shares to sell.

        Returns:
            ``(allowed, reason)`` tuple.
        """
        if quantity <= 0:
            return False, f"Quantity must be positive, got {quantity}"

        pos = self.get_position(symbol)
        if pos is None:
            return False, f"No position for {symbol}"

        available = float(pos.available_qty or 0)
        if available < quantity:
            return False, (
                f"Insufficient available shares for {symbol}: "
                f"need {quantity}, have {available} (T+1: {pos.total_qty} total)"
            )
        return True, ""

    # ------------------------------------------------------------------
    # Trade execution
    # ------------------------------------------------------------------

    def execute_buy(
        self,
        symbol: str,
        name: str,
        price: float,
        quantity: int,
        trade_date: date,
        commission_rate: Optional[float] = None,
        stamp_tax_rate: Optional[float] = None,
        transfer_fee_rate: Optional[float] = None,
        min_commission: Optional[float] = None,
        order_type: str = "MARKET",
        reason: Optional[str] = None,
        broker_order_id: Optional[int] = None,
        signal_id: Optional[int] = None,
        strategy_id: Optional[int] = None,
    ) -> dict:
        """Execute a BUY trade: reduce cash, increase position, record audit trail."""
        if self._use_sqlite3:
            import datetime as _dt
            gross = round(price * quantity, 2)
            fees = calculate_total_fee(gross, symbol, "BUY")
            total_cost = round(gross + fees["total"], 2)
            if self.cash < total_cost:
                raise ValueError(f"Insufficient cash: need {total_cost}, have {self.cash}")
            # #140 修(09-18): executed_at 的**日期部分**钉为 trade_date —— 撮合可能发生在
            # post_market 时段（实测最晚 19:21，跨午夜至次日 00:05），用 wall-clock 会让成交日期
            # 落到次日 ⇒ (a) num_trades_today 归属日错位 (b) 日频现金对账错配
            # （08-12 残差 −153,173.28 = 次日 00:05 三笔）。**时刻部分仍取 now()。**
            now = _dt.datetime.combine(trade_date, _dt.datetime.now().time()).isoformat()
            try:
                self._conn.execute("BEGIN")
                # Update cash
                self._conn.execute("UPDATE sim_portfolios SET cash=cash-? WHERE id=?",(total_cost,self._pf_id))
                # Update position (upsert)
                existing = self._conn.execute("SELECT total_qty, avg_cost FROM sim_positions WHERE portfolio_id=? AND symbol=?",(self._pf_id,symbol)).fetchone()
                if existing:
                    old_qty, old_cost = float(existing["total_qty"]), float(existing["avg_cost"])
                    new_qty = old_qty + quantity
                    new_cost = compute_buy_avg_cost(old_qty, old_cost, quantity, gross, fees["commission"], fees["transfer_fee"])
                    # 08-28 修: 原 holding_days=holding_days+1 把「加仓次数」也当「持有天数」,
                    # 同日 3 笔加仓 + 1 次 settle 就记成 holding_3d(实际持有 1 天), 导致 >7 天
                    # 强制减仓(trading_daemon.py:609)提前触发。持有天数只应由每日 settle_t1 递增。
                    self._conn.execute("UPDATE sim_positions SET total_qty=?, avg_cost=?, current_price=?, market_value=?, unrealized_pnl=? WHERE portfolio_id=? AND symbol=?",
                        (new_qty, new_cost, price, round(new_qty*price,2), round((price - new_cost) * new_qty, 2), self._pf_id, symbol))
                else:
                    self._conn.execute("INSERT INTO sim_positions(portfolio_id,symbol,total_qty,available_qty,avg_cost,current_price,market_value,unrealized_pnl,realized_pnl,total_dividend,holding_days) VALUES(?,?,?,0,?,?,?,0.0,0.0,0.0,0)",
                        (self._pf_id, symbol, quantity, round((gross+fees["commission"]+fees["transfer_fee"])/quantity,4), price, round(quantity*price,2)))
                # Record order + trade. reason 同时写 reason 列(简报反思数据化读取)和 notes 列(可读性);
                # signal_id/strategy_id 建立「信号→订单→成交」追溯链(此前恒 NULL → signal_id=0)。
                _reason_full = reason or ""
                cur = self._conn.execute("INSERT INTO sim_orders(portfolio_id,symbol,direction,order_type,quantity,limit_price,status,reason,notes,signal_id,strategy_id,placed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (self._pf_id,symbol,"BUY",order_type,quantity,price,"FILLED",_reason_full[:256],_reason_full,signal_id,strategy_id,now))
                oid = cur.lastrowid
                self._conn.execute("INSERT INTO sim_trades(order_id,portfolio_id,symbol,direction,quantity,price,amount,commission,stamp_tax,transfer_fee,total_cost,executed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (oid,self._pf_id,symbol,"BUY",quantity,price,gross,fees["commission"],fees["stamp_tax"],fees["transfer_fee"],total_cost,now))
                self._conn.execute("COMMIT")
                return {"success":True,"order_id":oid,"symbol":symbol,"direction":"BUY","quantity":quantity,"price":price}
            except Exception:
                self._conn.execute("ROLLBACK")
                raise
        # --- ORM path (original SQLAlchemy implementation) ---
        # --- Resolve rates ----------------------------------------------------
        comm_rate = (
            commission_rate
            if commission_rate is not None
            else float(self._portfolio.commission_rate)
        )
        st_rate = (
            stamp_tax_rate
            if stamp_tax_rate is not None
            else float(self._portfolio.stamp_tax_rate)
        )
        xfer_rate = (
            transfer_fee_rate
            if transfer_fee_rate is not None
            else self._transfer_fee_rate
        )
        min_comm = (
            min_commission
            if min_commission is not None
            else float(self._portfolio.min_commission)
        )

        # --- Validate ---------------------------------------------------------
        if quantity <= 0:
            raise ValueError(f"Buy quantity must be positive, got {quantity}")

        gross_amount = round(price * quantity, 2)
        fees = calculate_total_fee(
            gross_amount,
            symbol,
            "BUY",
            commission_rate=comm_rate,
            stamp_tax_rate=st_rate,
            transfer_fee_rate=xfer_rate,
            min_commission=min_comm,
        )
        total_cost = round(gross_amount + fees["total"], 2)

        self._refresh_portfolio()
        if float(self._portfolio.cash) < total_cost:
            raise ValueError(
                f"Insufficient cash: need {total_cost:.2f} CNY, "
                f"have {float(self._portfolio.cash):.2f} CNY"
            )

        # --- Record order -----------------------------------------------------
        # #140 修(09-18): 日期部分钉为 trade_date（理由同 execute_buy 的 sqlite3 分支）
        now = datetime.combine(trade_date, datetime.now().time())
        if broker_order_id is not None:
            order = self._session.get(SimOrder, broker_order_id)
            if order is None:
                raise ValueError(f"Broker order {broker_order_id} not found")
        else:
            order = SimOrder(
                portfolio_id=self._portfolio_id,
                symbol=symbol,
                direction="BUY",
                order_type=order_type,
                quantity=quantity,
                limit_price=price,
                status="PENDING",
                reason=reason,
                placed_at=now,
                notes=(
                    f"Buy {quantity} shares of {name} ({symbol}) at {price:.2f}"
                ),
            )
            self._session.add(order)
            self._flush()

        # --- Update cash ------------------------------------------------------
        self._portfolio.cash = round(float(self._portfolio.cash) - total_cost, 2)

        # --- Update position --------------------------------------------------
        pos = self.get_position(symbol)
        if pos is None:
            # New position.  T+1: all shares bought today are NOT available.
            pos = SimPosition(
                portfolio_id=self._portfolio_id,
                symbol=symbol,
                total_qty=quantity,
                available_qty=0,  # T+1 lock
                avg_cost=round((gross_amount + fees["commission"] + fees["transfer_fee"]) / quantity, 4),
                current_price=price,
                market_value=round(quantity * price, 2),
                unrealized_pnl=0.0,
                realized_pnl=0.0,
                total_dividend=0.0,
                holding_days=0,
            )
            self._session.add(pos)
        else:
            # Existing position: recalculate average cost.
            old_total_qty = float(pos.total_qty or 0)
            new_total_qty = old_total_qty + quantity

            # Buy-side cost basis includes commission + transfer fee, not stamp tax.
            pos.avg_cost = compute_buy_avg_cost(
                old_total_qty, float(pos.avg_cost or 0), quantity,
                gross_amount, fees["commission"], fees["transfer_fee"])
            pos.total_qty = new_total_qty
            # available_qty stays the same (T+1: new shares not sellable today)
            pos.current_price = price
            pos.market_value = round(new_total_qty * price, 2)
            pos.unrealized_pnl = round(
                float(pos.market_value) - (new_total_qty * float(pos.avg_cost)), 2
            )

            # 08-28 修: 原「加仓即 +1」把加仓次数当持有天数(见 sqlite 路径同款修复)。
            # 持有天数只由每日 settle_t1 递增, 加仓不推进天数。

        self._flush()

        # --- Record trade -----------------------------------------------------
        trade = SimTrade(
            order_id=order.id,
            portfolio_id=self._portfolio_id,
            symbol=symbol,
            direction="BUY",
            quantity=quantity,
            price=price,
            amount=gross_amount,
            commission=fees["commission"],
            stamp_tax=fees["stamp_tax"],
            transfer_fee=fees["transfer_fee"],
            total_cost=total_cost,
            executed_at=now,
        )
        self._session.add(trade)

        # --- Finalize order ---------------------------------------------------
        order.status = "FILLED"
        order.filled_at = now
        order.fill_price = price
        order.filled_qty = quantity

        self._commit()

        logger.info(
            "BUY  %s %s %d@%.2f  fees=%.2f  cash=%.2f",
            symbol, name, quantity, price, fees["total"], self._portfolio.cash,
        )

        return {
            "success": True,
            "order_id": order.id,
            "trade_id": trade.id,
            "symbol": symbol,
            "direction": "BUY",
            "quantity": quantity,
            "price": price,
            "amount": gross_amount,
            "fees": fees,
            "total_cost": total_cost,
            "cash_remaining": float(self._portfolio.cash),
            "executed_at": now.isoformat(),
        }

    def execute_sell(
        self,
        symbol: str,
        price: float,
        quantity: int,
        trade_date: date,
        name: str = "",
        commission_rate: Optional[float] = None,
        stamp_tax_rate: Optional[float] = None,
        transfer_fee_rate: Optional[float] = None,
        min_commission: Optional[float] = None,
        order_type: str = "MARKET",
        reason: Optional[str] = None,
        broker_order_id: Optional[int] = None,
        signal_id: Optional[int] = None,
        strategy_id: Optional[int] = None,
    ) -> dict:
        """Execute a SELL trade: increase cash, reduce position, record realised P&L."""
        if self._use_sqlite3:
            import datetime as _dt
            pos = self._conn.execute("SELECT total_qty,available_qty,avg_cost FROM sim_positions WHERE portfolio_id=? AND symbol=?",(self._pf_id,symbol)).fetchone()
            if not pos or float(pos["available_qty"]) < quantity:
                # 超卖: 返回失败而非抛异常, 避免单个超卖单中断整个 trading cycle 的信号循环
                # (多卖出路径竞争时 available_qty 已被其它路径减到不足, 只应跳过这一单)
                # ⚠⚠ 2026-09-29 `T9`（用户常设授权后的裁决 · 外部复核判 **(b) 只修归因**）：
                #   ⭐ 本分支【服务的是「超卖」这个目的】—— ⚠ 而 **T+0 ETF 的当日回转卖单
                #     **恰好也走到这里**，⭐ **但它不是超卖**（它有 `total_qty`，只是 `available_qty=0`）✓
                #   ⚠ 原先两种情况**都报「Insufficient shares」** ⇒ ⭐ **把「策略不允许 T+0」
                #     归因成了「股份不足」** —— ⭐ **静默的不是丢弃（它返回了 False），是【归因】** ✓
                #   ⭐ 判据（外部复核逐字）：「**当前意图取『不做 T+0』**；授权是流程裁决，
                #     ⛔ 不是风险偏好变更」⇒ ⭐ **⛔ 不改行为，只把归因说清** ✓
                #   ⛔ 本笔【不改】`success` / `order_id` / 可用数量 / 成交与仓位行为 ✓
                _avail = float(pos["available_qty"]) if pos else 0
                # ⚠ 判据【与 `trading_daemon.py` 的 `is_t0_etf` **逐字一致**】（货币/债券 511 ·
                #   跨境 513 · 商品 518）—— ⭐ **单一事实源**（⚠ 外部复核 Q2 点名的正是「两处口径」）✓
                _is_t0_etf = bool(pos) and symbol[:3] in ("511", "513", "518")
                if _is_t0_etf:
                    _why = (f"T0_DISALLOWED_BY_POLICY: T+1 available_qty gate; "
                            f"have={_avail}, need={quantity}")
                else:
                    _why = f"Insufficient shares: have {_avail}, need {quantity}"
                return {"success": False, "order_id": 0, "symbol": symbol,
                        "direction": "SELL", "quantity": quantity,
                        "reason": _why}
            gross = round(price * quantity, 2)
            fees = calculate_total_fee(gross, symbol, "SELL")
            net = round(gross - fees["total"], 2)
            pnl = compute_realized_pnl(gross, fees["total"], quantity, float(pos["avg_cost"]))
            # #140 修(09-18): 同 execute_buy —— executed_at 日期钉 trade_date
            now = _dt.datetime.combine(trade_date, _dt.datetime.now().time()).isoformat()
            try:
                self._conn.execute("BEGIN")
                new_qty = float(pos["total_qty"]) - quantity
                self._conn.execute("UPDATE sim_portfolios SET cash=cash+? WHERE id=?",(net,self._pf_id))
                if new_qty > 0:
                    self._conn.execute("UPDATE sim_positions SET total_qty=?,available_qty=available_qty-?,realized_pnl=realized_pnl+?,current_price=?,market_value=?,unrealized_pnl=? WHERE portfolio_id=? AND symbol=?",
                        (new_qty,quantity,pnl,price,round(new_qty*price,2),round((price - float(pos["avg_cost"])) * new_qty, 2),self._pf_id,symbol))
                else:
                    self._conn.execute("DELETE FROM sim_positions WHERE portfolio_id=? AND symbol=?",(self._pf_id,symbol))
                _reason_full = reason or ""
                cur = self._conn.execute("INSERT INTO sim_orders(portfolio_id,symbol,direction,order_type,quantity,limit_price,status,reason,notes,signal_id,strategy_id,placed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (self._pf_id,symbol,"SELL",order_type,quantity,price,"FILLED",_reason_full[:256],_reason_full,signal_id,strategy_id,now))
                oid = cur.lastrowid
                self._conn.execute("INSERT INTO sim_trades(order_id,portfolio_id,symbol,direction,quantity,price,amount,commission,stamp_tax,transfer_fee,total_cost,executed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (oid,self._pf_id,symbol,"SELL",quantity,price,gross,fees["commission"],fees["stamp_tax"],fees["transfer_fee"],net,now))
                self._conn.execute("COMMIT")
                return {"success":True,"order_id":oid,"symbol":symbol,"direction":"SELL","quantity":quantity,"price":price,"realized_pnl":pnl}
            except Exception:
                self._conn.execute("ROLLBACK")
                raise
        # --- ORM path (original SQLAlchemy implementation) ---
        # --- Resolve rates ----------------------------------------------------
        comm_rate = (
            commission_rate
            if commission_rate is not None
            else float(self._portfolio.commission_rate)
        )
        st_rate = (
            stamp_tax_rate
            if stamp_tax_rate is not None
            else float(self._portfolio.stamp_tax_rate)
        )
        xfer_rate = (
            transfer_fee_rate
            if transfer_fee_rate is not None
            else self._transfer_fee_rate
        )
        min_comm = (
            min_commission
            if min_commission is not None
            else float(self._portfolio.min_commission)
        )

        # --- Validate ---------------------------------------------------------
        if quantity <= 0:
            raise ValueError(f"Sell quantity must be positive, got {quantity}")

        pos = self.get_position(symbol)
        if pos is None:
            raise ValueError(f"No position for {symbol}")

        if float(pos.available_qty or 0) < quantity:
            raise ValueError(
                f"T+1 constraint: insufficient available shares for {symbol} "
                f"(need {quantity}, have {pos.available_qty})"
            )

        gross_amount = round(price * quantity, 2)
        fees = calculate_total_fee(
            gross_amount,
            symbol,
            "SELL",
            commission_rate=comm_rate,
            stamp_tax_rate=st_rate,
            transfer_fee_rate=xfer_rate,
            min_commission=min_comm,
        )
        net_proceeds = round(gross_amount - fees["total"], 2)

        # --- Realised P&L -----------------------------------------------------
        realized_pnl = compute_realized_pnl(gross_amount, fees["total"], quantity, float(pos.avg_cost))

        # --- Record order -----------------------------------------------------
        # #140 修(09-18): 同 execute_buy —— executed_at 日期钉 trade_date
        now = datetime.combine(trade_date, datetime.now().time())
        stock_label = f"{name} ({symbol})" if name else symbol
        if broker_order_id is not None:
            order = self._session.get(SimOrder, broker_order_id)
            if order is None:
                raise ValueError(f"Broker order {broker_order_id} not found")
        else:
            order = SimOrder(
                portfolio_id=self._portfolio_id,
                symbol=symbol,
                direction="SELL",
                order_type=order_type,
                quantity=quantity,
                limit_price=price,
                status="PENDING",
                reason=reason,
                placed_at=now,
                notes=f"Sell {quantity} shares of {stock_label} at {price:.2f}",
            )
            self._session.add(order)
            self._flush()

        # --- Update cash ------------------------------------------------------
        self._portfolio.cash = round(float(self._portfolio.cash) + net_proceeds, 2)

        # --- Update position --------------------------------------------------
        old_total_qty = float(pos.total_qty)
        new_total_qty = old_total_qty - quantity
        new_available_qty = float(pos.available_qty) - quantity

        pos.total_qty = new_total_qty
        pos.available_qty = max(new_available_qty, 0)
        pos.realized_pnl = round(float(pos.realized_pnl or 0) + realized_pnl, 2)

        if new_total_qty > 0:
            # Still holding some shares — update mark-to-market.
            pos.current_price = price
            pos.market_value = round(new_total_qty * price, 2)
            pos.unrealized_pnl = round(
                float(pos.market_value) - (new_total_qty * float(pos.avg_cost)), 2
            )
        else:
            # Fully closed — 删除持仓行, 而非置 0。
            # 此前只把 total_qty 置 0 不删行, 累积出 48 条 total_qty=0 的幽灵持仓。
            self._session.delete(pos)

        self._flush()

        # --- Record trade -----------------------------------------------------
        trade = SimTrade(
            order_id=order.id,
            portfolio_id=self._portfolio_id,
            symbol=symbol,
            direction="SELL",
            quantity=quantity,
            price=price,
            amount=gross_amount,
            commission=fees["commission"],
            stamp_tax=fees["stamp_tax"],
            transfer_fee=fees["transfer_fee"],
            total_cost=net_proceeds,
            executed_at=now,
        )
        self._session.add(trade)

        # --- Finalize order ---------------------------------------------------
        order.status = "FILLED"
        order.filled_at = now
        order.fill_price = price
        order.filled_qty = quantity

        self._commit()

        logger.info(
            "SELL %s %s %d@%.2f  fees=%.2f  net=%.2f  rpnl=%.2f  cash=%.2f",
            symbol, stock_label, quantity, price, fees["total"],
            net_proceeds, realized_pnl, self._portfolio.cash,
        )

        return {
            "success": True,
            "order_id": order.id,
            "trade_id": trade.id,
            "symbol": symbol,
            "direction": "SELL",
            "quantity": quantity,
            "price": price,
            "amount": gross_amount,
            "fees": fees,
            "net_proceeds": net_proceeds,
            "realized_pnl": realized_pnl,
            "cash_remaining": float(self._portfolio.cash),
            "executed_at": now.isoformat(),
        }

    # ------------------------------------------------------------------
    # Daily snapshot
    # ------------------------------------------------------------------

    def take_snapshot(self, snapshot_date: date) -> object:
        """Record an end-of-day portfolio snapshot."""
        if self._use_sqlite3:
            pos_val = self.positions_value
            total = self.cash + pos_val
            daily_pnl = total - self._yesterday_value
            daily_ret = daily_pnl / self._yesterday_value if self._yesterday_value > 0 else 0
            # T+1 解冻已移到 settle_t1() 独立方法(收盘后由调度器显式调用), take_snapshot 只写快照
            # #84 修(09-18): 原列清单漏了 `cumulative_pnl` 与 `num_trades_today` —— 二者在
            # `sim_daily_snapshots` 里是 **NOT NULL 且无 DEFAULT**(已读 DDL 确认；实跑同 DDL 复现
            # `IntegrityError: NOT NULL constraint failed: ...num_trades_today`) ⇒ 本 INSERT 必抛。
            # 调用方(trading_daemon)在同一 `try` 体内、且后面紧跟 `_record_trade_memory`
            # ⇒ 异常连带把**成交记忆**一起吞掉(猎豹盘中每笔成交的记忆全丢)。
            #
            # ⚠ 原「草案 diff」只补了 cumulative_pnl、**漏了 num_trades_today** —— 实跑仍抛。
            # `num_trades_today` 与下方 SQLAlchemy 分支(:862)同口径: 数当日 sim_trades。
            _tr = self._conn.execute(
                "SELECT COUNT(*) FROM sim_trades WHERE portfolio_id=? AND date(executed_at)=?",
                (self._pf_id, str(snapshot_date))).fetchone()
            num_trades_today = int(_tr[0]) if _tr and _tr[0] is not None else 0
            self._conn.execute("INSERT OR REPLACE INTO sim_daily_snapshots(portfolio_id,date,total_value,cash,positions_value,daily_pnl,cumulative_pnl,daily_return,cumulative_return,num_positions,num_trades_today) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (self._pf_id, str(snapshot_date), round(total,2), round(self.cash,2), round(pos_val,2), round(daily_pnl,2), round(total - self._pf_initial,2), round(daily_ret,6), round(total/self._pf_initial-1,6), 0, num_trades_today))
            self._conn.commit()
            # 不再改 _yesterday_value —— 保持「昨日收盘」锚点, 否则同日第二次快照 daily_pnl 塌为 0
            return {"total_value": total}
        self._refresh_portfolio()

        positions = self.get_active_positions()
        positions_value = sum(
            float(p.market_value or 0) for p in positions
        )
        num_positions = len(positions)

        total_val = round(float(self._portfolio.cash) + positions_value, 2)
        daily_pnl_val = round(total_val - self._yesterday_value, 2)
        cumulative_pnl_val = round(
            total_val - float(self._portfolio.initial_capital), 2
        )

        initial = float(self._portfolio.initial_capital)
        daily_return = (
            round(daily_pnl_val / self._yesterday_value, 6)
            if self._yesterday_value > 0
            else 0.0
        )
        cumulative_return_val = (
            round(total_val / initial - 1.0, 6) if initial > 0 else 0.0
        )

        # Count today's trades
        from sqlalchemy import func

        trades_today: int = (
            self._session.query(func.count(SimTrade.id))
            .where(SimTrade.portfolio_id == self._portfolio_id)
            .where(func.date(SimTrade.executed_at) == snapshot_date)
            .scalar()
        ) or 0

        # --- T+1 解冻已移到 settle_t1() 独立方法(收盘后由调度器显式调用) ---

        # --- Create snapshot --------------------------------------------------
        snapshot = SimDailySnapshot(
            portfolio_id=self._portfolio_id,
            date=snapshot_date,
            total_value=total_val,
            cash=float(self._portfolio.cash),
            positions_value=round(positions_value, 2),
            daily_pnl=daily_pnl_val,
            cumulative_pnl=cumulative_pnl_val,
            daily_return=daily_return,
            cumulative_return=cumulative_return_val,
            num_positions=num_positions,
            num_trades_today=trades_today,
        )

        # Check for existing snapshot on the same date (upsert pattern).
        existing = (
            self._session.query(SimDailySnapshot)
            .where(SimDailySnapshot.portfolio_id == self._portfolio_id)
            .where(SimDailySnapshot.date == snapshot_date)
            .first()
        )
        if existing is not None:
            # Update the existing row.
            for key, value in snapshot.__dict__.items():
                if key not in ("_sa_instance_state", "id", "portfolio_id", "date"):
                    setattr(existing, key, value)
            snapshot = existing
        else:
            self._session.add(snapshot)

        self._commit()

        # 不再改 _yesterday_value —— 保持「昨日收盘」锚点, 否则同日第二次快照 daily_pnl 塌为 0。
        # 跨日/新实例会通过 _load_yesterday_value 重新从 DB 载入正确的昨日锚点。

        logger.info(
            "Snapshot %s  total=%.2f  cash=%.2f  pos_val=%.2f  daily_pnl=%.2f  trades=%d",
            snapshot_date.isoformat(),
            total_val,
            self._portfolio.cash,
            positions_value,
            daily_pnl_val,
            trades_today,
        )

        return snapshot

    def settle_t1(self, settle_date: date) -> bool:
        """T+1 解冻(收盘后): 当日买入的股票解冻为可卖(available_qty=total_qty)。每日期仅一次。

        与 take_snapshot 解耦——take_snapshot 盘中也会被 daemon 调用, 若在其中解冻会盘中解冻成 T+0;
        本方法只在收盘后由调度器显式调用。返回是否执行了解冻。
        """
        if self._use_sqlite3:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS t1_settlement(portfolio_id INTEGER, date TEXT, PRIMARY KEY(portfolio_id, date))")
            settled = self._conn.execute(
                "SELECT 1 FROM t1_settlement WHERE portfolio_id=? AND date=?",
                (self._pf_id, str(settle_date))).fetchone() is not None
            if settled:
                return False
            self._conn.execute(
                "UPDATE sim_positions SET available_qty=total_qty, holding_days=COALESCE(holding_days,0)+1 "
                "WHERE portfolio_id=? AND total_qty>0", (self._pf_id,))
            self._conn.execute(
                "INSERT OR REPLACE INTO t1_settlement(portfolio_id, date) VALUES(?,?)",
                (self._pf_id, str(settle_date)))
            self._conn.commit()
            return True
        # ORM 路径
        from sqlalchemy import text as _text
        self._session.execute(_text(
            "CREATE TABLE IF NOT EXISTS t1_settlement(portfolio_id INTEGER, date TEXT, PRIMARY KEY(portfolio_id, date))"))
        settled = self._session.execute(
            _text("SELECT 1 FROM t1_settlement WHERE portfolio_id=:pid AND date=:d"),
            {"pid": self._portfolio_id, "d": str(settle_date)}).first() is not None
        if settled:
            return False
        for pos in self.get_all_positions():
            if pos.total_qty is not None and pos.total_qty > 0:
                pos.available_qty = pos.total_qty
                pos.holding_days = (pos.holding_days or 0) + 1
        self._session.execute(
            _text("INSERT OR REPLACE INTO t1_settlement(portfolio_id, date) VALUES(:pid, :d)"),
            {"pid": self._portfolio_id, "d": str(settle_date)})
        self._commit()
        return True

    # ------------------------------------------------------------------
    # Performance metrics
    # ------------------------------------------------------------------

    def get_performance_metrics(self) -> dict:
        """Return a summary dict of current portfolio performance.

        Returns:
            dict with keys:
                - ``portfolio_id`` (int)
                - ``name`` (str)
                - ``initial_capital`` (float)
                - ``total_value`` (float)
                - ``cash`` (float)
                - ``invested`` (float) -- sum of position market values
                - ``num_positions`` (int)
                - ``daily_pnl`` (float)
                - ``total_pnl`` (float) -- since inception
                - ``return_pct`` (float) -- cumulative return as percentage (e.g. 5.23)
                - ``daily_return_pct`` (float) -- today's return as percentage
        """
        self._refresh_portfolio()

        positions = self.get_active_positions()
        invested = sum(float(p.market_value or 0) for p in positions)

        total_val = round(float(self._portfolio.cash) + invested, 2)
        daily_pnl_val = round(total_val - self._yesterday_value, 2)
        total_pnl_val = round(
            total_val - float(self._portfolio.initial_capital), 2
        )

        initial = float(self._portfolio.initial_capital)
        return_pct = round((total_val / initial - 1.0) * 100, 2) if initial > 0 else 0.0
        daily_return_pct = (
            round(daily_pnl_val / self._yesterday_value * 100, 4)
            if self._yesterday_value > 0
            else 0.0
        )

        return {
            "portfolio_id": self._portfolio_id,
            "name": self._portfolio.name,
            "initial_capital": float(self._portfolio.initial_capital),
            "total_value": total_val,
            "cash": float(self._portfolio.cash),
            "invested": round(invested, 2),
            "num_positions": len(positions),
            "daily_pnl": daily_pnl_val,
            "total_pnl": total_pnl_val,
            "return_pct": return_pct,
            "daily_return_pct": daily_return_pct,
        }

    # ------------------------------------------------------------------
    # Snapshot history
    # ------------------------------------------------------------------

    def get_snapshots(
        self,
        start: date,
        end: date,
    ) -> list[SimDailySnapshot]:
        """Return daily snapshots in [*start*, *end*] ordered by date."""
        return self._portfolio_repo.get_snapshots(
            self._portfolio_id, start, end
        )

    def get_equity_curve(
        self,
        start: Optional[date] = None,
        end: Optional[date] = None,
    ) -> list[dict]:
        """Return a list of ``{date, total_value}`` dicts for charting.

        If *start* / *end* are omitted the full history is returned.
        """
        from datetime import date as date_type

        if start is None:
            start = date_type(2000, 1, 1)
        if end is None:
            end = date_type(2099, 12, 31)

        snapshots = self.get_snapshots(start, end)
        return [
            {"date": s.date.isoformat(), "total_value": s.total_value}
            for s in snapshots
        ]

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def close(self) -> None:
        """Close the underlying database session."""
        if self._use_sqlite3:
            try: self._conn.close()
            except: pass
            return
        try:
            self._session.close()
        except Exception:
            pass

    def __enter__(self) -> PaperPortfolio:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def __repr__(self) -> str:
        try:
            tv = self.total_value
            cash = self.cash
        except Exception:
            tv = 0.0
            cash = 0.0
        return (
            f"<PaperPortfolio(id={self._portfolio_id}, "
            f"name={self._portfolio.name!r}, "
            f"total={tv:,.2f}, cash={cash:,.2f})>"
        )
