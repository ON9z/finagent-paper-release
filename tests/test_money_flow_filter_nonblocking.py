# -*- coding: utf-8 -*-
"""`_apply_money_flow_filter` **绝不能在 tick 线程上发网络**（N10 漏掉的最后一处）。

## 背景（2026-09-23）

`_apply_money_flow_filter` 在 `_scan_signals` 的 `for s in signals:` 里被**逐个**调用
（单 tick **200~260 次**），而它原来调 `mf.get_flow(symbol)` —— 那个方法**未命中时会
`urlopen` + 3 次重试 + 1s/2s 阻塞 sleep**（`money_flow.get_cached` 的 docstring 与
`:90-91` 注释都写着；单只最坏 ~18s）⇒ 源不可用时 **200×18s ≈ 60 分钟** ⇒ tick 冻结。

⚠ 而它的**冷却只对 `RemoteDisconnected` 置位**（`money_flow.py:110`），**对超时失明**
⇒ 这是**单向守卫**（准则 05）：照观测到的那个失败形状造的，另一侧没有保护。

N10 已把 `_grade_signals` 的**三处**改成 `get_cached`，**唯独漏了 `_apply_money_flow_filter`**。
本文件钉住：**它只能读缓存**。
"""
from __future__ import annotations

import pathlib

import pytest

from src.agent.trading_daemon import TradingDaemon

ROOT = pathlib.Path(__file__).resolve().parent.parent


class _Bare(TradingDaemon):
    """只承载 `_apply_money_flow_filter`（它除方法接收者外不用任何实例状态）。"""

    def __init__(self):
        pass


@pytest.fixture
def seen_network(monkeypatch):
    """记录**任何**对 `get_flow`（= 会发网络的那个）的调用。

    ⚠ **在真单例上打补丁**（`get_money_flow_fetcher()` 是单例，实测过 `a is b`）。
      第一版我换掉了**工厂函数本身** ⇒ 测试里再调 `get_money_flow_fetcher()` 拿到的是
      代理实例 ⇒ 我对代理打 `get_cached` 的补丁**代码根本用不到**（每次都拿新代理）
      ⇒ 测试假绿。**是测试写错，不是代码错。**
    """
    from src.data import money_flow
    calls: list[str] = []
    mf = money_flow.get_money_flow_fetcher()          # **真单例**

    def _fake_get_flow(code, *a, **k):
        calls.append(code)
        return None

    monkeypatch.setattr(mf, "get_flow", _fake_get_flow)
    monkeypatch.setattr(money_flow, "request_prefetch", lambda codes: len(codes))
    return calls


def test_filter_never_calls_get_flow(seen_network):
    """核心：本函数**一次都不能**调 `get_flow`（那个会 urlopen + 重试 + 阻塞 sleep）。"""
    d = _Bare()
    for sym in ("600519", "000001", "300750"):
        d._apply_money_flow_filter(sym, 0.7, 0.01)
    assert seen_network == [], (
        f"`_apply_money_flow_filter` 调了 get_flow {len(seen_network)} 次 "
        f"⇒ tick 线程会被无界网络调用卡住（单 tick 200~260 次 ⇒ 最坏 ~60 分钟）")


def test_known_bad_the_detector_actually_sees_get_flow(seen_network):
    """对照：**旧实现**（直接调 get_flow）必须被同一个夹具抓到 —— 否则上一条是空泛的。"""
    from src.data.money_flow import get_money_flow_fetcher
    get_money_flow_fetcher().get_flow("600519")
    assert seen_network == ["600519"], "已知坏样本没被夹具看到 ⇒ 上面那条「无网络」结论不成立"


def test_cache_miss_passes_confidence_through(seen_network):
    """缓存未命中 ⇒ **原样返回 confidence**（这正是源死掉时的既有行为 ⇒ 改造行为中性）。"""
    d = _Bare()
    assert d._apply_money_flow_filter("600519", 0.73, 0.01) == pytest.approx(0.73)


def test_rules_still_apply_when_cache_has_data(monkeypatch, seen_network):
    """缓存**有**数据时，四条规则照旧生效（改造没有把功能一起砍掉）。"""
    from src.data import money_flow
    monkeypatch.setattr(money_flow.get_money_flow_fetcher(),
                        "get_cached", lambda code: {"main_net": 1.5})
    d = _Bare()
    # price_change > 0.005 且 main_net > 0 ⇒ +0.08
    assert d._apply_money_flow_filter("600519", 0.70, 0.01) == pytest.approx(0.78)
    # 不满足任一条件 ⇒ 不变
    assert d._apply_money_flow_filter("600519", 0.70, 0.0) == pytest.approx(0.70)


def test_no_get_flow_call_left_in_trading_daemon():
    """静态：`trading_daemon.py` 里**不得再出现** `get_flow(` 调用。

    ⚠ 这是**形状**判据（防回退），不是类别判据 —— 类别守卫是
      `scripts/unbounded_call_census.py --loops` + `tests/test_tick_path_network_registry.py`。
    """
    src = (ROOT / "src" / "agent" / "trading_daemon.py").read_text(encoding="utf-8")
    code = "\n".join(l for l in src.splitlines() if not l.strip().startswith("#"))
    assert "get_flow(" not in code, (
        "trading_daemon 里又出现了 get_flow( 调用 —— 它未命中会 urlopen+重试+阻塞 sleep，"
        "在 tick 线程上就是 08-26/09-22 那个冻结。要用 get_cached()。")
