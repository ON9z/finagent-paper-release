"""Paper trading broker — simulates order execution with realistic constraints.

Handles order lifecycle: PENDING → FILLED/CANCELLED/REJECTED
Simulates fills at next-day open (conservative) or same-day close.
"""

from datetime import date, datetime
from typing import Optional

from src.simulation.constraints import (
    check_t1_constraint, check_price_limit, check_circuit_breaker,
    check_st_stock, check_board_lot, check_sell_lot, validate_order,
)
from src.simulation.fee_calculator import calculate_total_fee
from src.simulation.matching import apply_slippage, compute_fill_price
from src.simulation.portfolio import PaperPortfolio
from src.utils.logging_config import get_logger

logger = get_logger(__name__)


# ---- 研究轨硬闸 (09-05) ----
# 快轨(猎豹 main_paper / 鳄鱼 portfolio_2)自 09-05 起永久降级为「研究轨」:
# 只产信号、不下单、不改持仓。place_order 入口在此闸死, 信号只写结构化日志供回测复盘。
# 故意不放 config, 要恢复快轨交易须改代码(把 FAST_TRACK_READ_ONLY 设回 False)。
# 注意: replay_* 账户(replay/driver.py 回放引擎)不受此闸, 回测照常成交。
FAST_TRACK_READ_ONLY = True
FAST_TRACK_ACCOUNTS = {"main_paper", "portfolio_2"}


class PaperBroker:
    """Simulated broker for paper trading.

    Manages order placement, validation, fill simulation, and trade recording.

    Usage:
        broker = PaperBroker(portfolio)
        order = broker.place_order(symbol="000001", direction="BUY",
                                    quantity=1000, order_type="MARKET")
        broker.process_pending_orders(trade_date, price_map)
    """

    def __init__(
        self,
        portfolio: PaperPortfolio,
        commission_rate: float = 0.00025,
        min_commission: float = 5.0,
        stamp_tax_rate: float = 0.0005,
        transfer_fee_rate: float = 0.00001,
        exclude_st: bool = True,
        t1_settlement: bool = True,
        fill_method: str = "next_open",  # "next_open" or "same_close"
    ):
        self.portfolio = portfolio
        self.commission_rate = commission_rate
        self.min_commission = min_commission
        self.stamp_tax_rate = stamp_tax_rate
        self.transfer_fee_rate = transfer_fee_rate
        self.exclude_st = exclude_st
        self.t1_settlement = t1_settlement
        self.fill_method = fill_method
        if not getattr(portfolio, '_use_sqlite3', False):
            from src.data.storage.repositories import OrderRepo
            self._order_repo = OrderRepo(portfolio._session)
        else:
            self._order_repo = None
        self._slippage = None  # Lazy-loaded from config

    def _portfolio_name(self) -> str:
        """账户名: sqlite3 路径用 _pf_name, ORM 路径用 _portfolio.name。"""
        return (getattr(self.portfolio, '_pf_name', None)
                or getattr(getattr(self.portfolio, '_portfolio', None), 'name', None)
                or 'main_paper')

    def _get_base_slippage(self, account_type: str = "hunter") -> float:
        """Account-aware base slippage. Hunter=0.1%, Validator=0.05%."""
        if account_type == "hunter":
            return 0.001  # 0.1% — 猎豹高频更敏感
        return 0.0005  # 0.05% — 鳄鱼低频

    def _get_impact_cost(self, symbol: str, quantity: int, price: float) -> float:
        """Estimate market impact: volume / avg_daily_volume × coefficient.

        Fetches 20-day average volume from daily_factor or stock_daily.
        Returns additional slippage as decimal.

        ⚠⚠ 2026-09-27 标注（账本 `A61` ④）—— ⭐ **本判据在【本项目当前量级下不约束】**
        ---------------------------------------------------------------------------
        ⭐ **实测依据**（引 `docs/d5-execution-gate-spec.md:83` 逐字，⛔ 不是我现编的）：
        「**实测**：本项目单票 **1 万元** / 中位股成交额 **7,831 万元** ⇒ **参与率 ≈ 0.0128%**
          ⇒ **比 `P_max=10%` 低约 400 倍**」

        ⇒ ⭐ 把它翻到本函数：`impact_ratio = quantity / avg_vol` 的量级 ≈ **1e-4**，
          而斜率 **0.02** ⇒ 实际返回值 ≈ **2e-6**（**0.0002%**），
          ⚠ 与 `_get_base_slippage` 的 **0.1% / 0.05%** 相比**小两个数量级** ⇒ ⭐ **它事实上被 base 淹没**。

        ⚠⚠ **为什么必须写下这句**（⛔ 不是洁癖）：⭐ 一个**看起来在工作**、实际**从不约束**的判据，
          会让人**误以为容量已被建模**（⚠ 而这正是 `A61` ① 记的那个已犯过的错：
          `finagent-overfalsification-review` 缺陷 D1「**容量闸门假设错：把账户总资金 50 万当单票金额 ⇒ 误杀 amihud**」）。
        ⚠ **本函数【没有被改】**：⛔ 系数/上限/返回式一字未动 ⇒ ⭐ **零行为变化**。
        ⭐ **要不要改那个数（或删这段）是【设计决定】**（⚠ 它属 D5 spec 的参数面）⇒ ⛔ 不在本笔射程。
        """
        try:
            import sqlite3
            from src.utils.config_loader import get_data_dir
            # Try daily_factor first (minute DB)
            conn = sqlite3.connect(str(get_data_dir() / "minute_bars.db"))
            row = conn.execute(
                "SELECT avg_volume_20d FROM daily_factor WHERE symbol=? ORDER BY trade_date DESC LIMIT 1",
                (symbol,)
            ).fetchone()
            conn.close()
            if row and row[0] and row[0] > 0:
                avg_vol = float(row[0])
                impact_ratio = quantity / max(avg_vol, 100)
                # 冲击成本上限 2%: 0.02 只是斜率系数, 订单量远大于日均量时
                # impact_ratio 可无限放大, 必须 clamp 住, 否则大单滑点失真
                return min(impact_ratio * 0.02, 0.02)
        except Exception:
            pass
        return 0.0  # Fallback: no impact cost

    def _get_slippage_penalty(self, symbol: str = None, quantity: int = 0,
                              price: float = 0, direction: str = "BUY") -> float:
        """Total slippage = base (account-aware) + impact cost.

        Returns multiplier: BUY pays price*(1+slippage), SELL receives price*(1-slippage).
        """
        # Base slippage from config
        if self._slippage is None:
            try:
                from src.utils.config_loader import get_config
                cfg = get_config()
                self._slippage = float(
                    cfg.get("simulation.slippage_penalty") or
                    cfg.get("simulation", {}).get("slippage_penalty", 0.002)
                )
            except Exception:
                self._slippage = 0.002

        # Account-aware enhancement: use portfolio name to infer account
        # PaperPortfolio 无 name 属性, 只有 _pf_name(sqlite3) / _portfolio.name(ORM)
        pf_name = self._portfolio_name()
        acct = "hunter" if (pf_name == "main_paper" or pf_name.startswith("replay_hunter_")) else "validator"
        base = self._get_base_slippage(acct)

        # Impact cost (only if we have symbol + quantity)
        impact = 0.0
        if symbol and quantity > 0 and price > 0:
            impact = self._get_impact_cost(symbol, quantity, price)

        # base+impact 为主(账户感知+冲击成本); config 仅作下限(最小值)。
        # 原 max(config, base+impact) 让 0.2% config 恒 > 0.05%/0.1% base, 账户区分失效。
        # ⚠ 2026-10-01 实测订正：本行的**参数次序不是修复** —— max 可交换，上两式恒等，
        #   这次改动是【零行为变化】。真正让「账户区分」恢复的是 config 的 0.002→0.0005
        #   (config/default.yaml 的 slippage_penalty 注已写明)；实测有效 self._slippage=0.0005
        #   ⇒ 兜底 0.002 **未被取到**，hunter/validator = 0.001002/0.000502 ⇒ 区分成立。
        return max(base + impact, self._slippage)

    def place_order(
        self,
        symbol: str,
        direction: str,
        quantity: int,
        order_type: str = "MARKET",
        limit_price: Optional[float] = None,
        strategy_id: Optional[int] = None,
        signal_id: Optional[int] = None,
        notes: Optional[str] = None,
    ) -> dict:
        """Place a new order. Returns order status dict.

        Args:
            symbol: Stock code (e.g., '000001').
            direction: 'BUY' or 'SELL'.
            quantity: Number of shares.
            order_type: 'MARKET', 'LIMIT', 'STOP_LOSS'.
            limit_price: Limit price (required for LIMIT orders).
            strategy_id: ID of strategy that generated this order.
            signal_id: ID of signal that generated this order.
            notes: Optional notes.

        Returns:
            {"success": bool, "order_id": int, "status": str, "reason": str}
        """
        # ---- 研究轨硬闸: 快轨只读, 信号只落日志, 不进资金路径 ----
        if FAST_TRACK_READ_ONLY and self._portfolio_name() in FAST_TRACK_ACCOUNTS:
            logger.info(
                "READ_ONLY_SKIPPED (研究轨: 只产信号不下单)",
                portfolio=self._portfolio_name(), symbol=symbol, direction=direction,
                quantity=quantity, order_type=order_type, limit_price=limit_price,
                strategy_id=strategy_id, signal_id=signal_id, notes=notes,
            )
            return {"success": False, "order_id": 0, "status": "SKIPPED",
                    "reason": "READ_ONLY (研究轨): 快轨已降级为研究沙盒, 不下单"}

        # Validate basic params
        if direction not in ("BUY", "SELL"):
            return {"success": False, "order_id": 0, "status": "REJECTED",
                    "reason": f"Invalid direction: {direction}"}

        if quantity <= 0:
            return {"success": False, "order_id": 0, "status": "REJECTED",
                    "reason": f"Invalid quantity: {quantity}"}

        # ⚠⚠ **T8 修复（2026-09-25 用户拍板）：手数校验【只对 BUY】** —— 卖出允许零股。
        #   **依据是项目自己已声明的规则**（不是我的推断）：
        #   `execution_ledger.py:323` 的 `sell` docstring 逐字「硬断言: 可卖数量(T+1)。
        #   **卖出允许零股(送转产物一次性卖出)**」。
        #   ⚠ 而 `check_board_lot(quantity, symbol=)`（`constraints.py:294`）**签名里没有
        #     `direction`** ⇒ 它认不出 SELL ⇒ 主板 `qty=50` 会算成 `adjusted=0, valid=False`
        #     ⇒ 本函数**一律拒** ⇒ ⛔ **送转产出的零股永久卖不出**（A 股允许零股卖出）。
        #   ⚠ 零股**真会产生**：`corporate_action` 的送转 `new_qty = round(rec_qty*(1+stk_div))`
        #     ⇒ 如 100 股 × 1.15 = **115 股**（非整手）。
        #   ⚠ SELL 的真正约束在别处且更强：`:182` `quantity > 0` + `:373-376` 的
        #     `available_qty`(T+1 可卖上限) ⇒ 放宽手数**不会**让越界卖单通过。
        if direction == "BUY":
            valid, adjusted = check_board_lot(quantity, symbol=symbol)
            if not valid:
                return {"success": False, "order_id": 0, "status": "REJECTED",
                        "reason": f"Quantity must be a multiple of the board lot"}
            quantity = adjusted

        # ⚠⚠ **T8（2026-09-25 用户逐条给定）: 卖出手数规则** —— ⚠ **必须放在这里**
        #   （`place_order` 顶部、**两条路径分叉之前**），因为：
        #   · sqlite 路径（`:204-227`）会 `return self.portfolio.execute_sell(...)` 直接走掉；
        #   · ORM 路径才走到 `_validate_order_for_execution`。
        #   ⚠ 而**生产走的是 sqlite 路径**（记忆 `finagent-corporate-action.md:23`：
        #     「生产账户 main_paper/portfolio_2 走 sqlite3 路径」）
        #   ⇒ ⚠ 我第一版把它加在 `_validate_order_for_execution` 里 ⇒ **生产根本不经过** ——
        #     `work-style-wired-but-never-seen` 的活样本（**是接线测试把它抓出来的**）。
        #   ⚠ 口径见 `constraints.check_sell_lot` 的 docstring（**以交易所原文为准**）：
        #     主板/创业板 `q % 100 == 0 或 q % 100 == h % 100`；科创板/北交所 `q >= 下限 或 q == h`。
        #     ⚠ 本注释原写「四条见 …」—— 那「四条」是 2026-09-25 已撤回的一版口径
        #     （我在用户口述之外自加了 `q > odd_h`），⛔ 不再是四条，别再按它读。
        #   ⚠ 取不到持仓量时**不下这一判**（交给后面的 available/T+1 兜），免得把
        #     "读不到持仓"误判成"超卖"。
        if direction == "SELL":
            _pos = self.portfolio.get_position(symbol)
            _held = getattr(_pos, "qty", None) if _pos is not None else None
            if _held:
                _ok, _why = check_sell_lot(quantity, _held, symbol)
                if not _ok:
                    return {"success": False, "order_id": 0, "status": "REJECTED",
                            "reason": _why}

        # Sqlite3 path: delegate to portfolio directly (no ORM)
        if getattr(self.portfolio, '_use_sqlite3', False):
            price = limit_price if limit_price is not None else 0
            # MARKET/STOP_LOSS 卖单缺 limit_price 时，从持仓 current_price 兜底。
            # (此前 price=0 直接 REJECT，导致不带限价的市价止损/止盈单静默失效)
            if price <= 0 and direction == "SELL":
                try:
                    pos = self.portfolio.get_position(symbol)
                    price = float(getattr(pos, "current_price", 0) or getattr(pos, "avg_cost", 0) or 0)
                except Exception:
                    price = 0
            if price <= 0:
                return {"success": False, "order_id": 0, "status": "REJECTED",
                        "reason": f"Invalid price: {limit_price}"}
            if direction == "BUY":
                return self.portfolio.execute_buy(
                    symbol=symbol, name="", price=price,
                    quantity=quantity, trade_date=date.today(), order_type=order_type,
                    reason=notes, signal_id=signal_id, strategy_id=strategy_id)
            else:
                return self.portfolio.execute_sell(
                    symbol=symbol, price=price,
                    quantity=quantity, trade_date=date.today(), order_type=order_type,
                    reason=notes, signal_id=signal_id, strategy_id=strategy_id)

        # Create order (ORM path)
        from src.data.storage.models import SimOrder
        order = SimOrder(
            portfolio_id=self.portfolio.portfolio_id,
            symbol=symbol,
            direction=direction,
            order_type=order_type,
            quantity=quantity,
            limit_price=limit_price,
            status="PENDING",
            strategy_id=strategy_id,
            signal_id=signal_id,
            notes=notes,
            placed_at=datetime.now(),
        )

        self._order_repo.create_order(order)
        logger.info("Order placed", order_id=order.id, symbol=symbol,
                    direction=direction, quantity=quantity)

        return {
            "success": True,
            "order_id": order.id,
            "status": "PENDING",
            "reason": "Order placed successfully",
        }

    def process_pending_orders(
        self,
        trade_date: date,
        price_map: dict[str, dict],
        skip_slippage: bool = False,
    ) -> dict:
        """Process all pending orders with current prices.

        For each PENDING order:
        1. Get fill price
        2. Validate against constraints (price limits, T+1, ST, funds, shares)
        3. If valid: execute trade

        If skip_slippage=True, the config-level slippage penalty is skipped
        (caller has already applied its own adverse-fill modeling).
        4. If invalid: reject with reason

        Args:
            trade_date: Trading date.
            price_map: {symbol: {"open": float, "close": float, "pre_close": float,
                                  "limit_up": float, "limit_down": float, "is_st": int}}

        Returns:
            {"processed": int, "filled": int, "rejected": int, "details": [...]}
        """
        # sqlite3 direct path: orders execute immediately in place_order, no pending queue
        if self._order_repo is None:
            return {"processed": 0, "filled": 0, "rejected": 0, "details": []}

        pending = self._order_repo.get_pending_orders(self.portfolio.portfolio_id)

        result = {
            "processed": len(pending),
            "filled": 0,
            "rejected": 0,
            "details": [],
        }

        for order in pending:
            try:
                price_info = price_map.get(order.symbol)
                if not price_info:
                    self._reject_order(order.id, f"No price data for {order.symbol}")
                    result["rejected"] += 1
                    continue

                # Determine fill price
                fill_price = self._get_fill_price(order, price_info)

                # Apply slippage penalty (account-aware + impact cost)
                if not skip_slippage:
                    slippage = self._get_slippage_penalty(
                        symbol=order.symbol, quantity=order.quantity,
                        price=fill_price, direction=order.direction)
                    fill_price = apply_slippage(fill_price, order.direction, slippage)

                # Validate
                valid, reason = self._validate_order_for_execution(
                    order, fill_price, price_info
                )

                if not valid:
                    self._reject_order(order.id, reason)
                    result["rejected"] += 1
                    result["details"].append({
                        "order_id": order.id,
                        "symbol": order.symbol,
                        "status": "REJECTED",
                        "reason": reason,
                    })
                    continue

                # Execute
                trade_result = self._execute_order(order, fill_price, trade_date)

                if trade_result["success"]:
                    self._fill_order(order.id, fill_price, order.quantity)
                    result["filled"] += 1
                    result["details"].append({
                        "order_id": order.id,
                        "symbol": order.symbol,
                        "direction": order.direction,
                        "quantity": order.quantity,
                        "fill_price": fill_price,
                        "status": "FILLED",
                        "trade": trade_result,
                    })
                else:
                    self._reject_order(order.id, trade_result.get("reason", "Execution failed"))
                    result["rejected"] += 1

            except Exception as e:
                logger.error("Order processing failed", order_id=order.id, error=str(e))
                self._reject_order(order.id, f"Error: {str(e)}")
                result["rejected"] += 1

        logger.info("Orders processed", **result)
        return result

    def _get_fill_price(self, order, price_info: dict) -> float:
        """Determine fill price based on order type and fill method."""
        # Market price: next_open → open, same_close → close
        if self.fill_method == "next_open":
            market_price = price_info.get("open", price_info.get("close", 0))
        else:
            market_price = price_info.get("close", price_info.get("open", 0))
        # LIMIT 单的 min/max 逻辑统一由 matching.compute_fill_price 处理
        return compute_fill_price(order.order_type, order.direction,
                                  market_price, order.limit_price)

    def _validate_order_for_execution(
        self, order, fill_price: float, price_info: dict
    ) -> tuple[bool, str]:
        """Run all validation checks. Returns (valid, reason)."""

        # Price limit check
        # ⭐ 2026-09-30（账本 `128`）：原为容差式 `abs(...) < 0.01`（「恰好等于」）⇒ ⚠ 越过涨跌停即**放行**；
        #   ⭐ 改成与 `constraints.check_price_limit` 同口径 ✓
        #   ⚠ `.get(..., fill_price)` 的缺省是**自己** ⇒ 槽位缺失时原来恒 True，⭐ 现在也恒 True（行为不变）✓
        is_limit_up = fill_price >= price_info.get("limit_up", fill_price)
        is_limit_down = fill_price <= price_info.get("limit_down", fill_price)

        allowed, reason = check_circuit_breaker(is_limit_up, is_limit_down, order.direction)
        if not allowed:
            return False, reason

        # ST stock check
        if self.exclude_st and price_info.get("is_st", 0) > 0:
            return False, "ST stocks excluded"

        # T+1 check for SELL
        if order.direction == "SELL" and self.t1_settlement:
            position = self.portfolio.get_position(order.symbol)
            if position:
                available = position.available_qty or 0
                if available < order.quantity:
                    return False, f"T+1: insufficient available shares (have {available}, need {order.quantity})"

        # Fund check for BUY
        if order.direction == "BUY":
            estimated_cost = fill_price * order.quantity
            fees = calculate_total_fee(
                estimated_cost, order.symbol, order.direction,
                self.commission_rate, self.stamp_tax_rate, self.transfer_fee_rate,
                self.min_commission,
            )
            total_cost = estimated_cost + fees["total"]
            if self.portfolio.cash < total_cost:
                return False, f"Insufficient funds: need {total_cost:.2f}, have {self.portfolio.cash:.2f}"

        return True, "OK"

    def _execute_order(
        self, order, fill_price: float, trade_date: date
    ) -> dict:
        """Execute a validated order. Returns trade result dict."""
        try:
            if order.direction == "BUY":
                return self.portfolio.execute_buy(
                    symbol=order.symbol,
                    name="",  # Will be looked up
                    price=fill_price,
                    quantity=order.quantity,
                    trade_date=trade_date,
                    commission_rate=self.commission_rate,
                    stamp_tax_rate=self.stamp_tax_rate,
                    transfer_fee_rate=self.transfer_fee_rate,
                    min_commission=self.min_commission,
                    broker_order_id=order.id,
                )
            else:
                return self.portfolio.execute_sell(
                    symbol=order.symbol,
                    price=fill_price,
                    quantity=order.quantity,
                    trade_date=trade_date,
                    commission_rate=self.commission_rate,
                    stamp_tax_rate=self.stamp_tax_rate,
                    transfer_fee_rate=self.transfer_fee_rate,
                    min_commission=self.min_commission,
                    broker_order_id=order.id,
                )
        except Exception as e:
            return {"success": False, "reason": str(e)}

    def _fill_order(self, order_id: int, fill_price: float, fill_qty: int):
        """Mark order as FILLED."""
        self._order_repo.update_status(
            order_id, "FILLED",
            fill_price=fill_price,
            filled_qty=fill_qty,
            filled_at=datetime.now(),
        )

    def _reject_order(self, order_id: int, reason: str):
        """Mark order as REJECTED."""
        self._order_repo.update_status(order_id, "REJECTED", reason=reason)
