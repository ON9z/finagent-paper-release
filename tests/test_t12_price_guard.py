"""T12 验收：执行账本的价格必须 > 0（2026-09-24 用户拍板）。

## 缺陷本体（读码实测）
`execution_ledger.py` 模块头 `:11-13` 的**设计三原则**第 1 条逐字：
「**模拟真实券商账户的全部确定性约束, 作为硬断言 —— 违反即 REJECTED 报错**」。
⚠ 而 `buy` / `sell` / `record_ipo_win` 三个动作**只断言了 `qty`，⛔ 没断言 `price`**：
`buy("600519", qty=1_000_000, price=0)` ⇒ `amount=0` ⇒ `fee` 取**佣金下限 5** ⇒ `total=5`
⇒ ⭐ **「¥5 买了 100 万股」**。`_check_price_limit` 拦不住它（只判「买入价 ≥ 涨停价」）。

## 类 vs 点（⚠ 全文复查的结论）
grep 出「10 个函数体含 `price`」是**假阳性**（命中了注释/别的变量）。**逐个读签名后真正的类是 3 个**：
`buy` · `sell` · `record_ipo_win`。
⭐ 而 `record_fill` **不需要单独加** —— 它把 `fill_price` 直接传给 `self.buy/sell`（`:383/:385`）
且 `:388-389` 把失败原样返回 ⇒ **传递地被保护**（本测试第 5 例就是验这一条）。

⚠ 只碰临时库（`monkeypatch` 掉模块级 `DB`），⛔ 不碰生产库。
"""
from __future__ import annotations

import math
import sqlite3

import pytest

from src.simulation import execution_ledger as el


def _ledger(tmp_path, monkeypatch):
    db = tmp_path / "exec.db"
    monkeypatch.setattr(el, "DB", str(db))
    lg = el.ExecutionLedger()
    # 建 schema + 账户（走它自己的路径，⛔ 不自造 schema）
    # ⚠ `check_limit=False`：本测试不测涨跌停；而 `_check_price_limit` 要读 `stock_daily`
    #   （那个表在临时库里不存在 ⇒ 不关掉会先炸在那里，喂不到靶）。
    r = lg.buy("600519", 100, 100.0, "2026-09-24 10:00:00", check_limit=False)
    assert r.get("ok"), f"前置失败（本测试的基线）：{r}"
    # 让上面那笔可卖（T+1：正常当日 available_qty=0 ⇒ sell 会先在 T+1 断言处返回，喂不到靶）
    c = sqlite3.connect(str(db))
    c.execute("UPDATE exec_positions SET available_qty=100 WHERE symbol='600519'")
    c.commit()
    c.close()
    # `stock_daily` 空表：让 `_prev_close` 返回 None ⇒ 涨跌停断言【跳过】(其 `:229-230` 的既定行为)
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE IF NOT EXISTS stock_daily (code TEXT, date TEXT, close REAL)")
    c.commit()
    c.close()
    return lg, str(db)


def test_buy_rejects_nonpositive_price(tmp_path, monkeypatch):
    """⭐ 已知坏样本：price=0 必须被拒（修前它会记成「¥5 买 100 万股」）。"""
    lg, _ = _ledger(tmp_path, monkeypatch)
    # ⚠ 契约（用户 2026-09-25 #1）：**参数非法抛 `ValueError`**（业务拒绝才返回 {"ok":False}）
    with pytest.raises(ValueError) as ei:
        lg.buy("600519", 100, 0, "2026-09-24 10:00:00")
    assert "价格" in str(ei.value), f"异常信息不对：{ei.value}"


def test_buy_rejects_nan(tmp_path, monkeypatch):
    """⚠ NaN：`not (p > 0)` 对 NaN 为真 ⇒ 必须拒（否则 amount=NaN 进账本）。"""
    lg, _ = _ledger(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        lg.buy("600519", 100, math.nan, "2026-09-24 10:00:00")


def test_buy_accepts_positive_price(tmp_path, monkeypatch):
    """⚠ 反向夹逼：不许「一律拒」。0.01 也是合法价，必须放行。"""
    lg, _ = _ledger(tmp_path, monkeypatch)
    r = lg.buy("600519", 100, 0.01, "2026-09-24 10:00:00")
    assert r.get("ok") is True, f"0.01 被误拒：{r}"
    assert r["total"] > 0


def test_sell_rejects_nonpositive_price(tmp_path, monkeypatch):
    """sell 的 price<=0 同样抛（⚠ 前置必须让持仓【可卖】，否则它先撞 T+1 断言）。"""
    lg, _ = _ledger(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        lg.sell("600519", 100, 0, "2026-09-24 10:00:00")


def test_record_fill_protected_transitively(tmp_path, monkeypatch):
    """⭐ 传递保护：`record_fill` 把 `fill_price` 传给 buy/sell ⇒ 也必须被拒。

    ⚠ 这正是**唯一显式绕过涨跌停断言**的那条路（`check_limit=False`）⇒ 之前完全无保护。
    """
    lg, _ = _ledger(tmp_path, monkeypatch)
    # ⚠ 传递的是【异常】而不是失败码：`record_fill` 是 Track B **人工跟单入口**
    #   ⇒ 参数错该**响亮**（人在跟前），⛔ 不该静默返回失败码（用户 #4 也要求"异常回滚订单"）。
    with pytest.raises(ValueError):
        lg.record_fill("BUY", "600519", 100, 0, "2026-09-24 10:00:00")


def test_ipo_win_rejects_nonpositive_price(tmp_path, monkeypatch):
    """record_ipo_win 是第三个动作，同样要拒。"""
    lg, _ = _ledger(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        lg.record_ipo_win("600519", 100, 0, "2026-09-24 10:00:00")


@pytest.mark.parametrize("bad", [0, -1, -0.01, 0.0])
def test_bad_price_helper_class(bad, tmp_path, monkeypatch):
    """⚠ 守**类别**非形状：0 / 负数 / -0.0 全都要抛。"""
    lg, _ = _ledger(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        lg.buy("600519", 100, bad, "2026-09-24 10:00:00")


# ─── 裁决 #1 的三动作统一：qty<=0 / 买非整手也要抛 ────────────────────────────

def test_buy_non_lot_raises(tmp_path, monkeypatch):
    """⚠ 裁决 #1：**买非 100 倍也抛**（原来 `return` ⇒ 静默跳过）。"""
    lg, _ = _ledger(tmp_path, monkeypatch)
    with pytest.raises(ValueError) as ei:      # ⚠ `LedgerValidationError` 是 `ValueError` 子类
        lg.buy("600519", 115, 10.0, "2026-09-24 10:00:00", check_limit=False)
    assert "整手" in str(ei.value)


def test_buy_zero_qty_raises(tmp_path, monkeypatch):
    lg, _ = _ledger(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        lg.buy("600519", 0, 10.0, "2026-09-24 10:00:00", check_limit=False)


def test_sell_zero_qty_raises(tmp_path, monkeypatch):
    """⚠ 裁决 #1：`sell` 的 `qty<=0` 是**参数非法** ⇒ 抛（⛔ 与"超过可卖"那条业务拒绝分开）。"""
    lg, _ = _ledger(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        lg.sell("600519", 0, 10.0, "2026-09-24 10:00:00", check_limit=False)


def test_sell_over_available_still_returns(tmp_path, monkeypatch):
    """⚠ 反向：**超过可卖是业务拒绝 ⇒ 仍 `ok:False`**，⛔ 不许抛（否则语义混了）。"""
    lg, _ = _ledger(tmp_path, monkeypatch)
    r = lg.sell("600519", 999, 10.0, "2026-09-24 10:00:00", check_limit=False)
    assert r.get("ok") is False and "T+1" in str(r.get("reason", "")), r


def test_ipo_win_zero_qty_raises(tmp_path, monkeypatch):
    lg, _ = _ledger(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        lg.record_ipo_win("600519", 0, 10.0, "2026-09-24 10:00:00")


def test_exception_is_valueerror_subclass():
    """⚠ 契约形状：自定义异常必须是 `ValueError` 子类（老接法不断链）。"""
    from src.simulation.execution_ledger import LedgerValidationError
    assert issubclass(LedgerValidationError, ValueError)
