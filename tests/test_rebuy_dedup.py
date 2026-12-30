"""同一 session 内对同一 symbol 重复 BUY 的去重（#142 的验收）。

存在理由:
  实测两例 ——
    · 08-05 `300290`：11:14:24 + 11:22:17，各 5000 股，**信号路径**，同 `morning_close` session
    · 08-13 `000063`：14:30:09 + 14:45:43，各 1700 股，**`radar_redeploy`** 路径
      （`_auto_prune_positions` 每 15min 触发两次 → `_redeploy_cash` 两次）
  ⇒ **定性 = bug**（不是「分批建仓」设计）：`_redeploy_cash` 成功后 `return` 只买 1 只，
    但**无 session 级去重**。

修法: 加 `_session_bought(symbol, cooldown_s=1800)` / `_mark_bought(symbol)`，
      在 **两条路径各自**的 BUY 落单前判重。

  ⚠ **不动共享的 `place_order`** —— 底层统一去重会**影响合法的分批建仓**（如 `async_orders`
     的「分批入场」），故两路径各自加。

TDD 状态: 现在应 **FAIL（红）** —— 这两个方法尚不存在。
"""
from __future__ import annotations

import time

import pytest

from src.agent.trading_daemon import TradingDaemon


def _bare(**attrs) -> TradingDaemon:
    """不走 __init__（避免起线程/连库），只造最小对象。"""
    d = TradingDaemon.__new__(TradingDaemon)
    d._status = {}
    for k, v in attrs.items():
        setattr(d, k, v)
    return d


def test_helpers_exist():
    assert hasattr(TradingDaemon, "_session_bought"), "_session_bought 不存在 ⇒ #142 未修"
    assert hasattr(TradingDaemon, "_mark_bought"), "_mark_bought 不存在 ⇒ #142 未修"


def test_first_buy_not_blocked():
    """首次买入必须放行（去重不能拦掉正常交易）。"""
    if not hasattr(TradingDaemon, "_session_bought"):
        pytest.fail("_session_bought 不存在 ⇒ #142 未修")
    d = _bare()
    assert d._session_bought("300290") is False


def test_second_buy_within_cooldown_blocked():
    """冷却期内第二次 ⇒ 拦（这正是 08-05/08-13 两例的形态）。"""
    if not hasattr(TradingDaemon, "_session_bought"):
        pytest.fail("_session_bought 不存在 ⇒ #142 未修")
    d = _bare()
    d._mark_bought("300290")
    assert d._session_bought("300290") is True


def test_different_symbol_not_affected():
    """不同 symbol 不受影响（去重必须按 symbol 粒度）。"""
    if not hasattr(TradingDaemon, "_session_bought"):
        pytest.fail("_session_bought 不存在 ⇒ #142 未修")
    d = _bare()
    d._mark_bought("300290")
    assert d._session_bought("000063") is False


def test_after_cooldown_allowed_again():
    """超过冷却期 ⇒ 放行（避免把「去重」做成「永久禁买」）。"""
    if not hasattr(TradingDaemon, "_session_bought"):
        pytest.fail("_session_bought 不存在 ⇒ #142 未修")
    d = _bare()
    d._recent_buys = {"300290": time.time() - 3600}      # 1 小时前
    assert d._session_bought("300290", cooldown_s=1800) is False


def test_cooldown_boundary():
    """边界: 恰好在冷却期内/外。"""
    if not hasattr(TradingDaemon, "_session_bought"):
        pytest.fail("_session_bought 不存在 ⇒ #142 未修")
    d = _bare()
    now = time.time()
    d._recent_buys = {"X": now - 1799}
    assert d._session_bought("X", cooldown_s=1800) is True, "1799s < 1800 ⇒ 应拦"
    d._recent_buys = {"X": now - 1801}
    assert d._session_bought("X", cooldown_s=1800) is False, "1801s > 1800 ⇒ 应放行"


def test_redeploy_path_uses_dedup():
    """源码级: `_redeploy_cash` 必须在落单前查重（它正是 08-13 那条路径）。"""
    import inspect
    src = inspect.getsource(TradingDaemon._redeploy_cash)
    assert "_session_bought" in src or "recent_buys" in src, \
        "_redeploy_cash 未加去重 ⇒ 08-13 的 radar_redeploy 重复买入会复现"
