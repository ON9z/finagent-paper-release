# -*- coding: utf-8 -*-
"""守卫：`board_lot_qty` 必须按【交易所手数规则】折股数（账本 `957`）。

## 为什么有它（2026-11-07）

前身 `_lot_size(symbol) -> int` 返回 ``200 if 688 else 100``，而**调用点把那个数当
「必须的整数倍」用** ⇒ 688 与北交所被砍到整百/整两百，与交易所规则不符：

| 板块 | 交易所规则 | 旧式实际 |
|------|-----------|---------|
| 科创板 688 | 最低 200，**1 股递增** | 200 的整数倍 |
| 北交所 8/4/9 | 最低 100，**1 股递增** | 100 的整数倍 |
| 主板/创业板 | 最低 100，100 股整数倍 | 100 的整数倍 ✓ |

影子对比 432 组：**36.3% 不同**，全在 688（59%）与北交所（57%），主板 0%。
⇒ 主板读数是**对照**：改造**不该**动它（准则 17：半个修复比没有更误导）。

## 这个守卫守什么、不守什么

- ✅ **守**：三个板块各自的 (最低, 递增) 都成立；不足最低 ⇒ 返回 0.0（不是按 0 股下单）；
  且结果能通过**同一个事实源** `check_board_lot` 的校验（准则 32：量到的那份 = 写下的那份）。
- ⛔ **不守**：`get_board_lot_rule` 自己的规则表对不对 —— 那是 `constraints.py` 的声明，
  这里只断言**消费方**与它一致。

## 空泛性自证

`test_old_formula_would_differ_on_688_and_bse` 用**旧式公式**做已知坏样本：
若某天有人把 `board_lot_qty` 改回整百逻辑，该用例**当场变红**；同时它断言主板**不变**，
⇒ 这条判据在**放松**（把 688 当主板）方向上也有效，⛔ 不是单向断言。
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.simulation.constraints import check_board_lot, get_board_lot_rule  # noqa: E402
from src.simulation.execution_ledger import board_lot_qty  # noqa: E402


def _old_lot_qty(symbol: str, budget: float, price: float) -> float:
    """前身语义（已知坏样本）：``_lot_size`` 的返回值被当整数倍用。"""
    lot = 200 if str(symbol).strip().startswith("688") else 100
    return float(int(float(budget) / float(price) / lot) * lot)


@pytest.mark.parametrize(
    "symbol, budget, expected",
    [
        # 科创板：250 股 > 最低 200，且 1 股递增 ⇒ 250 合法（旧式只给 200）
        ("688017", 250.0, 250.0),
        # 北交所：157 股 > 最低 100，且 1 股递增 ⇒ 157 合法（旧式只给 100）
        ("830799", 157.0, 157.0),
        # 主板：157 股 ⇒ 必须是 100 的整数倍 ⇒ 100（与旧式相同 = 对照）
        ("600519", 157.0, 100.0),
        # 创业板：同上 100 的整数倍
        ("300750", 157.0, 100.0),
    ],
)
def test_increment_follows_exchange_rule(symbol, budget, expected):
    got = board_lot_qty(symbol, budget, 1.0)
    assert got == expected, f"{symbol}: 期望 {expected}，实际 {got}"


@pytest.mark.parametrize(
    "symbol, budget",
    [
        ("688017", 150.0),  # 科创板最低 200 ⇒ 150 不足
        ("830799", 50.0),   # 北交所最低 100 ⇒ 50 不足
        ("600519", 50.0),   # 主板最低 100 ⇒ 50 不足
    ],
)
def test_below_minimum_returns_zero_not_a_partial_order(symbol, budget):
    assert board_lot_qty(symbol, budget, 1.0) == 0.0


@pytest.mark.parametrize("price", [0.0, -1.0])
def test_non_positive_price_returns_zero(price):
    assert board_lot_qty("600519", 100_000.0, price) == 0.0


@pytest.mark.parametrize("budget", [0.0, -5.0])
def test_non_positive_budget_returns_zero(budget):
    assert board_lot_qty("600519", budget, 10.0) == 0.0


@pytest.mark.parametrize("symbol, budget", [("688017", 250.0), ("830799", 157.0), ("600519", 1000.0)])
def test_result_passes_the_same_fact_source(symbol, budget):
    """量到的那份 = 写下的那份：结果必须被 `check_board_lot` 判为合法且无需调整。"""
    qty = board_lot_qty(symbol, budget, 1.0)
    assert qty > 0
    min_qty, inc = get_board_lot_rule(symbol)
    assert qty >= min_qty
    assert (qty - min_qty) % inc == 0
    valid, adjusted = check_board_lot(qty, symbol=symbol)
    assert valid is True, f"{symbol} 的 {qty} 被 check_board_lot 判非法"
    assert adjusted == qty


def test_old_formula_would_differ_on_688_and_bse():
    """已知坏样本对照：旧式在这两个板块上必然给出**更小**的值，主板则**相同**。

    ⛔ 这条不是重复断言 —— 它证明上面那组期望值**不是恒真的**：
    若把 `board_lot_qty` 改回整百逻辑，`test_increment_follows_exchange_rule` 会红，
    而本用例会先在「新值 > 旧值」这一半上红。
    """
    for symbol, budget in [("688017", 250.0), ("830799", 157.0)]:
        new = board_lot_qty(symbol, budget, 1.0)
        old = _old_lot_qty(symbol, budget, 1.0)
        assert new > old, f"{symbol}: 新式 {new} 不大于旧式 {old} ⇒ 改造没生效"

    # 对照方向：主板必须**不变** —— 否则就是把「看得见的噪声换成看不见的污染」
    for symbol in ("600519", "300750"):
        assert board_lot_qty(symbol, 157.0, 1.0) == _old_lot_qty(symbol, 157.0, 1.0)
