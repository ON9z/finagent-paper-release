# -*- coding: utf-8 -*-
"""账本 `A115` 回归：`dual_portfolio` 取实时价**必须有调用方侧的截止**。

## ⚠ 本文件验的是【卡死时能不能止血】，⛔ 不是「timeout 参数存不存在」

`docs/anchor/handoff/000266.md` 与 `000373.md` 两笔**已裁过** A115 的前提：
三条腿各自**名义上**有超时（sina 15s / tencent 10s / mootdx 8s），⚠ 而本仓自己的判据是
「`urlopen(timeout=)` 在 **Windows SSL read 卡死时不生效**」（`src/data/prefetch.py` 模块头；
曾卡 21 分钟）⇒ ⭐ **那三个数不构成界**（`000373.md` 逐字：**测量更干净 ≠ 判据更强**）。

⇒ 真判据 = 喂一个**永不返回**的取价，看它**在截止附近返回**（而不是跟着卡）。

## 自证（准则 10）

`test_known_bad_baseline_actually_hangs` 拿**同一份坏样本**喂给**没有截止**的调用
⇒ 必须真的卡住。⚠ 没有这条，「上一个测试通过」可能只是因为夹具根本没坏。
"""
from __future__ import annotations

import time

import pytest

from src.simulation import dual_portfolio as dp


def _hang(*_a, **_kw):
    """已知坏样本：永不返回。"""
    time.sleep(600)
    return None


def test_known_bad_baseline_actually_hangs(monkeypatch):
    """对照：同一份坏样本喂给**裸调用** ⇒ 确实卡住（否则本文件的结论不成立）。"""
    import threading
    from src.data.sources.sina_client import SinaClient
    monkeypatch.setattr(SinaClient, "get_stock_quotes", _hang, raising=True)
    sc = SinaClient(cache_enabled=False)
    done = threading.Event()

    def _naive():
        try:
            sc.get_stock_quotes(["000001"])
        finally:
            done.set()

    t = threading.Thread(target=_naive, daemon=True)
    t.start()
    assert not done.wait(0.5), "已知坏样本 0.5s 内返回了 ⇒ 夹具失效，本文件结论不成立"


def test_hung_quote_fetch_returns_within_deadline(monkeypatch):
    """核心：永不返回的取价 ⇒ 必须在截止附近返回 `{}`（⛔ 不是跟着卡）。"""
    from src.data.sources.sina_client import SinaClient
    monkeypatch.setattr(SinaClient, "get_stock_quotes", _hang, raising=True)
    monkeypatch.setattr(dp, "_quote_threads", [], raising=True)
    monkeypatch.setattr(dp, "_QUOTE_DEADLINE_S", 0.5, raising=True)
    t0 = time.time()
    out = dp._fetch_realtime_prices(["000001"])
    dt = time.time() - t0
    assert out == {}, "超时应返回空映射（调用点据此回退库内价），实际 %r" % (out,)
    assert dt < 2.5, "必须在截止(0.5s)附近返回，实际 %.1fs" % dt


def test_fast_fetch_passes_through(monkeypatch):
    """反向：取价很快时，值**原样透出**（⛔ 别把守卫改成新的故障源）。"""
    import pandas as pd
    from src.data.sources.sina_client import SinaClient
    df = pd.DataFrame([{"code": "000001", "price": 12.34}])
    monkeypatch.setattr(SinaClient, "get_stock_quotes", lambda *a, **k: df, raising=True)
    monkeypatch.setattr(dp, "_quote_threads", [], raising=True)
    assert dp._fetch_realtime_prices(["000001"]) == {"000001": pytest.approx(12.34)}
    # ⚠ 且跑完的线程要被**划掉**（否则上限会永久挡住健康源）
    assert [t for t in dp._quote_threads if t.is_alive()] == [], "跑完的线程没有被划掉"


def test_registry_caps_abandoned_threads(monkeypatch):
    """准则 13「准入 ≠ 清理」：源持续不可用 ⇒ 丢弃的线程必须有上限，⛔ 不能单调累积。"""
    from src.data.sources.sina_client import SinaClient
    monkeypatch.setattr(SinaClient, "get_stock_quotes", _hang, raising=True)
    monkeypatch.setattr(dp, "_quote_threads", [], raising=True)
    monkeypatch.setattr(dp, "_QUOTE_DEADLINE_S", 0.2, raising=True)
    monkeypatch.setattr(dp, "_QUOTE_THREADS_MAX", 2, raising=True)
    for i in range(6):
        t0 = time.time()
        assert dp._fetch_realtime_prices(["00000%d" % i]) == {}
        if i >= dp._QUOTE_THREADS_MAX:          # 触顶后应当**不再发起**（立刻返回）
            assert time.time() - t0 < 0.15, (
                "第 %d 次仍花了 %.2fs ⇒ 触顶后还在发起新线程" % (i + 1, time.time() - t0))
    live = [t for t in dp._quote_threads if t.is_alive()]
    assert len(live) <= dp._QUOTE_THREADS_MAX, (
        "被丢弃的线程 %d 个 > 上限 %d ⇒ 只准入不回收，会单调累积"
        % (len(live), dp._QUOTE_THREADS_MAX))


def test_the_inline_unguarded_call_is_gone():
    """静态（形状判据）：`get_metrics` 里**不再**有裸的 `get_stock_quotes` 调用。

    ⚠ 这是一条**形状**判据，⛔ 不是类别判据：它只挡「有人把内联写法改回来」。
      真正的类别守卫是 `scripts/unbounded_call_census.py --loops`（人读）。
    """
    import ast
    import pathlib
    src = pathlib.Path("src/simulation/dual_portfolio.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    offenders = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or node.name != "get_metrics":
            continue
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) \
                    and sub.func.attr == "get_stock_quotes":
                offenders.append(sub.lineno)
    assert not offenders, (
        "get_metrics 里又出现了裸的 get_stock_quotes 调用（行 %s）⇒ 卡死时调用线程会被永久占住"
        % offenders)
    assert "_fetch_realtime_prices(" in src, "取价没走 _fetch_realtime_prices ⇒ 截止没了"
