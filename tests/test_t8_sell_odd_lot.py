"""T8 验收：`place_order` 的手数校验只对 BUY（2026-09-25 用户拍板）。

## 缺陷本体（读码实测）
`paper_broker.place_order` 原先**无条件** `check_board_lot(quantity, symbol=symbol)`
并 `if not valid: REJECTED`。⚠ 而 `constraints.check_board_lot`（`:294`）的**签名里没有
`direction`** ⇒ 它认不出 SELL ⇒ 主板 `qty=50` 算成 `adjusted=0, valid=False` ⇒ **一律拒**。
⇒ ⛔ **送转产出的零股永久卖不出** —— 而 `corporate_action` 的送转 `new_qty =
round(rec_qty*(1+stk_div))` 真会产生非整手（如 100 股 × 1.15 = **115 股**）。

## 依据是【项目自己已声明的规则】（⛔ 不是我的推断）
`execution_ledger.py:323` 的 `sell` docstring 逐字：「硬断言: 可卖数量(T+1)。
**卖出允许零股(送转产物一次性卖出)**」。

## 本测试测【接线】（⭐ 直接测新加的那个分支）
monkeypatch `check_board_lot` 记录它**有没有被调用**：
① **BUY** ⇒ 必须被调用（手数闸门仍在）；
② ⭐ **SELL** ⇒ **必须不被调用**（修前会调用 ⇒ 旧代码必红）。
⚠ 另加一条前提断言：`check_board_lot(115)` 在主板上确实是「非法」（这就是零股会被拒的原因）。
⚠ 用桩 portfolio：`_use_sqlite3=False` 且不在 SELL 路径上走深（本测试只关心手数闸门）。
"""
from __future__ import annotations

import pytest

from src.simulation import paper_broker as pb
from src.simulation.constraints import check_board_lot


class _StubPortfolio:
    """⚠ 走 **sqlite 委托路径**（`_use_sqlite3=True`）：`place_order` 会直接调
    `execute_buy`/`execute_sell`（`paper_broker.py:218-227`）⇒ 桩只需记下**它被调过**，
    这样断言就能落在「**那笔单真的穿过了手数闸门**」上，⛔ 不必构造整个 ORM。"""

    _use_sqlite3 = True
    calls: list

    def __init__(self):
        self.calls = []

    # ⚠ 默认 None（第一版测试用）；接线测试会把它换成带 qty 的桩
    position = None

    def get_position(self, symbol):            # noqa: D102
        return self.position

    def execute_buy(self, **k):                # noqa: D102
        self.calls.append(("BUY", k.get("quantity")))
        return {"success": True, "order_id": 1, "status": "FILLED", "price": k.get("price")}

    def execute_sell(self, **k):               # noqa: D102
        self.calls.append(("SELL", k.get("quantity")))
        return {"success": True, "order_id": 2, "status": "FILLED", "price": k.get("price")}


def _broker(monkeypatch=None):
    """⚠ 必须把 `FAST_TRACK_READ_ONLY` 关掉：**它在手数校验【之前】就短路**
    （日志逐字 `READ_ONLY_SKIPPED (研究轨: 只产信号不下单)`）⇒ 不关就喂不到靶。
    ⭐ 这本身也是一条结论：**生产下 `place_order` 根本走不到手数校验**
    ⇒ `T8` 是「被一个默认值挡着的未来路径」（与 `C5` 同族）。
    """
    if monkeypatch is not None:
        import src.data.storage.repositories as _r
        monkeypatch.setattr(_r, "OrderRepo", lambda *a, **k: object(), raising=False)
        monkeypatch.setattr(pb, "FAST_TRACK_READ_ONLY", False)
    return pb.PaperBroker(_StubPortfolio())


@pytest.fixture()
def spy(monkeypatch):
    calls = []
    real = pb.check_board_lot

    def _spy(quantity, *a, **k):
        calls.append(quantity)
        return real(quantity, *a, **k)

    monkeypatch.setattr(pb, "check_board_lot", _spy)
    return calls


def test_premise_115_is_illegal_lot():
    """⚠ 前提：主板 `115` 确实是「非法手数」⇒ 这就是零股被拒的机理。"""
    # ⚠ `adjusted` 是 **100**（不是 0）—— 而 `place_order` 在 `if not valid` 就拒，
    #   拒绝路径上**根本不用** `adjusted` ⇒ 所以 115 股被整体拒掉。
    valid, adjusted = check_board_lot(115, symbol="600519")
    assert valid is False and adjusted == 100, (valid, adjusted)
    assert check_board_lot(100, symbol="600519")[0] is True
    # ⚠ 科创板更严重：100 股也非法（最低 200）
    assert check_board_lot(100, symbol="688017")[0] is False


def test_buy_still_gated(spy, monkeypatch):
    """① 反向：BUY 的手数闸门必须仍在（⛔ 别把修复做成"谁都不查"）。"""
    r = _broker(monkeypatch).place_order(symbol="600519", direction="BUY", quantity=115)
    assert spy == [115], f"BUY 竟然没查手数：{spy}"
    assert r.get("success") is False
    assert "board lot" in r.get("reason", ""), f"拒绝理由不对：{r}"


def test_sell_not_gated_on_lot(spy, monkeypatch):
    """⭐ 主判据：SELL 115 股（送转产物）**不许**因手数被拒 —— 且必须**真的走到 execute_sell**。"""
    b = _broker(monkeypatch)
    r = b.place_order(symbol="600519", direction="SELL", quantity=115,
                      order_type="LIMIT", limit_price=10.0)
    assert spy == [], f"SELL 竟然去查手数了：{spy}"
    assert "board lot" not in str(r.get("reason", "")), f"SELL 被手数拒了：{r}"
    assert b.portfolio.calls == [("SELL", 115)], f"没走到 execute_sell：{b.portfolio.calls}"


def test_buy_100_still_ok(spy, monkeypatch):
    """⚠ 反向：BUY 100 股照常放行、且走到 execute_buy（⛔ 别修成"BUY 全拒"）。"""
    b = _broker(monkeypatch)
    b.place_order(symbol="600519", direction="BUY", quantity=100,
                  order_type="LIMIT", limit_price=10.0)   # ⚠ 缺 price 会撞 :215 的 Invalid price
    assert spy == [100]
    assert b.portfolio.calls == [("BUY", 100)], f"没走到 execute_buy：{b.portfolio.calls}"


# ─────────────────────────────────────────────────────────────────────────────
# ⚠ 接线测试：**新加的那一判真的被调用了吗**（第一版测试的桩返回 None ⇒ 会跳过它）
# ─────────────────────────────────────────────────────────────────────────────

class _Pos:
    qty = 150          # ⚠ 持仓 150（含 50 零股）
    available_qty = 150


def test_wiring_sell_lot_is_enforced(monkeypatch):
    """⭐ 接线：持仓 150、卖 **120**（零股被拆：卖 20 留 30）⇒ 必须被 `check_sell_lot` 拒。

    ⚠⚠ **本条原先喂的是「卖 50」** —— 而按交易所原文（深交所投教逐字：
    「卖出股票时，余额不足100股部分，应当一次性申报卖出」），**卖 50 是合法的**
    （它就是「把不足 100 股的那 50 一次性卖出」）。⛔ 旧断言编码的是**我自造的一条
    过度限制**（`q > odd_h`「至少含 1 手」），已在 ② → ③ 版撤回。
    ⇒ 判据换成**真的拆零股**：120 = 卖掉 20 股零股、留下 30 股 ⇒ 非法。
    """
    b = _broker(monkeypatch)
    b.portfolio.position = _Pos()
    r = b.place_order(symbol="600519", direction="SELL", quantity=120,
                      order_type="LIMIT", limit_price=10.0)
    assert "手数" in str(r.get("reason", "")), f"没走到手数判：{r}"
    assert b.portfolio.calls == [], "被拒的单不该走到 execute_sell"


def test_wiring_sell_lot_allows_full_exit(monkeypatch):
    """⚠ 反向：持仓 150、全部卖出 150 ⇒ 必须放行并走到 execute_sell。"""
    b = _broker(monkeypatch)
    b.portfolio.position = _Pos()
    b.place_order(symbol="600519", direction="SELL", quantity=150,
                  order_type="LIMIT", limit_price=10.0)
    assert b.portfolio.calls == [("SELL", 150)], f"没走到 execute_sell：{b.portfolio.calls}"


def test_wiring_sell_lot_allows_selling_the_odd_part(monkeypatch):
    """⭐ 接线（**新版才合法的那一格**）：持仓 150、卖 50 ⇒ 必须走到 execute_sell。

    ⚠ 它是「接线 + 口径」的交叉判据：光改 `check_sell_lot` 而 `paper_broker` 那条
    老路还留着旧判据的话，这一格会红。"""
    b = _broker(monkeypatch)
    b.portfolio.position = _Pos()
    b.place_order(symbol="600519", direction="SELL", quantity=50,
                  order_type="LIMIT", limit_price=10.0)
    assert b.portfolio.calls == [("SELL", 50)], f"没走到 execute_sell：{b.portfolio.calls}"
