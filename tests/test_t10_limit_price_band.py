"""T10 前提验收：断路检查必须用【实际下单限价】，不是现价。

## 缺陷本体（读码 + 实测）
`trading_daemon.py` 的同步 LIMIT 路径把下单价定为 `round(price*1.005, 2)`（BUY），
而**断路检查原先拿的是 `price`**（`check_price_limit(symbol, price, …)`）。
⇒ ⚠ **存在一个 0.5% 宽的带**：`price ∈ (涨停/1.005, 涨停)` 时检查**通过**，
却以**高于涨停**的价下单（例：涨停 110.00、现价 109.80 ⇒ 限价 110.35）。

⚠ 实测至今 **0 行**越界（`sim_trades` vs `stock_daily.limit_up/limit_down` 全表对账）
—— 但那是被 `#23`/`#24~#28` 追涨过滤**经验性地**挡着，⛔ 不是安全保证。

## 本测试测的是【前提】，不是接线（⚠ 接线由结构核负责）
用**真的** `check_price_limit` 喂同一个价格，看两个判据是否给出不同结论：
① ⭐ **已知坏样本**：`check_price_limit(现价)` **放行** 而 `check_price_limit(限价)` **拦下**
   —— 这两条一起，就是"必须改"的证明；
② 反向：离涨停很远时**两者都放行**（⛔ 别把修复做成"什么都拦"）。
"""
from __future__ import annotations

import pytest

from src.simulation.constraints import check_price_limit, check_circuit_breaker

# 主板 10%：前收 100.00 ⇒ 涨停 110.00 / 跌停 90.00
PREV = 100.0
MARKET = "SH"
IS_ST = 0


def _blocked(px: float, direction: str = "BUY") -> bool:
    lim = check_price_limit("600519", px, PREV, MARKET, IS_ST)
    ok, _ = check_circuit_breaker(lim.get("is_limit_up", False),
                                  lim.get("is_limit_down", False), direction)
    return not ok


def test_premise_band_exists():
    """⭐ 核心前提：`price=109.80`（< 涨停）放行，而 `price*1.005=110.35`（> 涨停）被拦。

    ⚠ 这一条若为假 ⇒ T10 不成立 ⇒ 那才该关掉 T10。它现在是**真的**。
    """
    price = 109.80
    limit_o = round(price * 1.005, 2)
    assert limit_o == 110.35, f"算出来的限价不是 110.35: {limit_o}"
    assert _blocked(price) is False, "现价 109.80 本应放行（< 涨停 110.00）"
    assert _blocked(limit_o) is True, "限价 110.35 本应被拦（> 涨停 110.00）"


def test_far_from_limit_both_pass():
    """⚠ 反向夹逼：离涨停远时两个判据都要放行（⛔ 别修成一律拦）。"""
    price = 100.0
    assert _blocked(price) is False
    assert _blocked(round(price * 1.005, 2)) is False


def test_sell_side_symmetric():
    """⚠ 对称性：跌停方向同理 —— `price*0.995` 可能低于跌停价。"""
    price = 90.40                      # 跌停 90.00
    limit_o = round(price * 0.995, 2)  # 89.95 < 90.00 ⇒ 应被拦
    assert limit_o == 89.95, f"算出来的限价不是 89.95: {limit_o}"
    assert _blocked(price, "SELL") is False, "现价 90.40 本应放行（> 跌停 90.00）"
    assert _blocked(limit_o, "SELL") is True, "限价 89.95 本应被拦（< 跌停 90.00）"
