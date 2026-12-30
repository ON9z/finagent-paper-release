"""撮合核心纯函数 — 四套撮合引擎共用口径。

FinAgent 存在四套撮合实现:
  1. Backtester           — 内存 dict 持仓, close 成交
  2. PaperBroker(ORM)     — SimOrder/SimTrade 表, next_open 成交
  3. PaperBroker(sqlite3) — sim_positions/sim_orders 表, 立即成交
  4. AsyncOrderManager    — pending_orders 队列, limit 撮合

四套的存储层不同(内存/SQLAlchemy/raw sqlite3), 但「怎么算」应当一致:
成交价、滑点、加权成本、已实现盈亏。本模块把这些计算收敛为纯函数,
四套撮合统一调用, 保证数字口径一致(回测与实盘可比的关键)。

存储层保持分离; 本模块不碰任何 DB/ORM 状态, 只做纯计算。
"""
from __future__ import annotations

from typing import Optional


def apply_slippage(price: float, direction: str, slippage: float) -> float:
    """逆向滑点: BUY 加价(买贵), SELL 减价(卖便宜)。

    Args:
        price: 原始成交价。
        direction: "BUY" 或 "SELL"。
        slippage: 滑点比例(如 0.002 = 0.2%)。<=0 或 None 时返回原价。

    Returns:
        调整后的成交价(保留 2 位小数)。
    """
    if not price or price <= 0 or not slippage or slippage <= 0:
        return price
    # 滑点比例上限: 超过 50% 无实际意义, 且会放大异常输入(SELL 减价可跌穿 0)
    slippage = min(slippage, 0.5)
    if direction == "BUY":
        return round(price * (1 + slippage), 2)
    filled = round(price * (1 - slippage), 2)
    # 成交价下限保护: A股最小报价单位 0.01, 绝不允许负价/0 价
    return max(filled, 0.01)


def compute_fill_price(
    order_type: str,
    direction: str,
    market_price: float,
    limit_price: Optional[float] = None,
) -> float:
    """成交价计算(不含滑点)。

    LIMIT 单(有限价): BUY 取 min(市场价, 限价), SELL 取 max(市场价, 限价)。
    MARKET/其他: 直接取市场价。
    「市场价」由调用方按场景决定(回测=close, 实盘=open/当前价),
    此处只统一 order_type 与限价的 min/max 逻辑。
    """
    if order_type == "LIMIT" and limit_price is not None and limit_price > 0:
        if direction == "BUY":
            return min(market_price, limit_price)
        return max(market_price, limit_price)
    return market_price


def compute_buy_avg_cost(
    old_qty: float,
    old_cost: float,
    buy_qty: int,
    gross_amount: float,
    commission: float,
    transfer_fee: float,
) -> float:
    """买入后的加权平均成本(含佣金+过户费, 不含印花税 — 印花税仅卖出收取)。

    Args:
        old_qty: 买入前持仓数量(0 表示新建仓)。
        old_cost: 买入前平均成本(新建仓时为 0)。
        buy_qty: 本次买入数量。
        gross_amount: 成交额(price * buy_qty)。
        commission: 佣金。
        transfer_fee: 过户费(沪市)。

    Returns:
        新的加权平均成本(保留 4 位小数)。
    """
    total_qty = float(old_qty or 0) + float(buy_qty)
    if total_qty <= 0:
        return 0.0
    cost_basis = float(old_qty or 0) * float(old_cost or 0) + gross_amount + commission + transfer_fee
    return round(cost_basis / total_qty, 4)


def compute_realized_pnl(
    gross_amount: float,
    fees_total: float,
    sell_qty: int,
    avg_cost: float,
) -> float:
    """卖出已实现盈亏 = (成交额 - 总费用) - 卖出数量 × 平均成本。

    Args:
        gross_amount: 成交额(price * sell_qty)。
        fees_total: 总费用(佣金+印花税+过户费)。
        sell_qty: 卖出数量。
        avg_cost: 持仓平均成本。

    Returns:
        已实现盈亏(保留 2 位小数)。
    """
    return round(gross_amount - fees_total - float(sell_qty) * float(avg_cost or 0), 2)
