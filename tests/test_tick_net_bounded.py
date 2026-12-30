# -*- coding: utf-8 -*-
"""W8（2026-09-25）改单的双向回归锁 —— tick 线程上两处无界取数。

## 改了什么
- **通道 2**：`TradingDaemon._check_all_stop_loss` 里的 `sc.get_stock_quotes(symbols)`
  原是**无调用方侧截止**的同步网络调用，且在 tick 线程上（`_tick` 是唯一调用者）
  ⇒ 源卡住会把整个 tick 挂住 ⇒ `last_tick` 停滞 >300s ⇒ liveness 判 frozen ⇒ watchdog 杀进程。
  现包 `_bounded_fetch`（15s 调用方侧截止）。
- **通道 1**：`should_sell` 内**逐股**调用的 `get_relative_strength([symbol])` 与
  `get_market_temperature()`（两者都无截止、且每仓位各一次）**提举**到 `for pos` 循环外，
  **每 tick 至多一次**，且这剩下的单次**也包** `_bounded_fetch`。
  ⚠ 提举与封顶**互补**：只提举 ⇒ 那 1 次仍可无限挂；只封顶 ⇒ 2×M 次排队吃光全局额度
  （`_QUOTE_THREADS_MAX=6`）⇒ **风控通道被非风控路径挤出**。

## 本文件的两条判据（双向，缺一不可）
- **T1**：给了 `rel_strength_map` / `market_temp` ⇒ `should_sell` **不得**再去取数（否则提举白做）；
  传 `None` ⇒ **必须**自己取（否则其它调用点静默失去该维度）。
- **T2**：下游挂死 ⇒ `_check_all_stop_loss` **在截止内返回**，且**不调用**下游消费者
  （`_check_stop_loss_portfolio_sqlite` / `_check_t3_exit`）。
  ⚠ **防空满足**：必须断言那个「挂死的取数」**真的被发起过**，否则「没调用下游」可能只是因为
  它在更早的地方就返回了（例：`sim_positions` 为空 ⇒ `if not rows: return`）。
  ⛔ 全程不碰生产库：`sqlite3.connect` 与 `SinaClient` 都被换成桩。
"""
from __future__ import annotations

import sqlite3
import threading
import time
import types

import pytest

from src.agent.intelligent_sell import IntelligentSellDecider
from src.agent.trading_daemon import TradingDaemon


# ══════════════════════════════════════════════════════════════════════════════
# T1 —— 通道 1：should_sell 的「给了就别取 / 没给必须取」
# ══════════════════════════════════════════════════════════════════════════════


def _decider_with_spies(rel_map=None, temp="RANGING"):
    """造一个真 decider，但把三个取数点换成会记账的桩（⛔ 不出网）。"""
    d = IntelligentSellDecider()
    calls = {"rel": 0, "temp": 0}

    def _rel(symbols):
        calls["rel"] += 1
        return dict(rel_map or {})

    def _temp():
        calls["temp"] += 1
        return temp

    d.get_relative_strength = _rel
    d.get_market_temperature = _temp
    d.get_model_confidence = lambda symbol: None   # 分钟模型已下线 ⇒ 恒 None、不出网
    return d, calls


def test_should_sell_uses_provided_map_and_does_not_fetch():
    """T1-a：给了 `rel_strength_map` / `market_temp` ⇒ **一次取数都不许发生**。"""
    d, calls = _decider_with_spies(rel_map={"600519": -5.0})
    out = d.should_sell("600519", holding_days=6, gain_pct=-1.0,
                        portfolio_name="main_paper", session="normal_trading",
                        rel_strength_map={"600519": -5.0}, market_temp="BEAR")
    assert calls["rel"] == 0, "提举后 should_sell 不得再自己取相对强弱（否则提举是空的）"
    assert calls["temp"] == 0, "提举后 should_sell 不得再自己取市场温度"
    # 用传进来的 -5.0 命中 Rule3(BEAR, rel<-2) ⇒ 卖出
    assert out["sell"] is True and "跑输大盘" in out["reason"], out


def test_should_sell_falls_back_when_not_provided():
    """T1-b（反向）：两个参数都是 None ⇒ **必须**自己取（其它调用点不受影响）。"""
    d, calls = _decider_with_spies(rel_map={"600519": -5.0})
    out = d.should_sell("600519", holding_days=6, gain_pct=-1.0,
                        portfolio_name="main_paper", session="normal_trading")
    assert calls["rel"] == 1, "回退路径必须自己取一次相对强弱"
    assert calls["temp"] == 1, "回退路径必须自己取一次市场温度"
    # ⚠ 本测试**只**判「有没有取数」这条契约，⛔ 不判「哪一条规则命中」——
    #   规则优先级是 `should_sell` 自己的设计（`RANGING` 下 Rule4 会先于 Rule5 命中），
    #   在这里断言具体理由会变成**测规则顺序**，与本改单无关。（我第一版就是这么写错的。）
    assert set(out) >= {"sell", "reason", "urgency"}, out


def test_should_sell_none_sentinel_distinguishes_empty_string():
    """T1-c：哨兵必须是 `None` —— 传 `market_temp=""` 时**不得**回退去取（否则哨兵语义退化）。"""
    d, calls = _decider_with_spies(temp="BEAR")
    d.should_sell("600519", holding_days=1, gain_pct=0.0,
                  portfolio_name="main_paper", session="normal_trading",
                  rel_strength_map={"600519": 0.0}, market_temp="")
    assert calls["temp"] == 0, "空串是【显式传入的值】，不该被当成「没传」"


# ══════════════════════════════════════════════════════════════════════════════
# T2 —— 通道 2：下游挂死 ⇒ 截止内返回且不触碰下游消费者
# ══════════════════════════════════════════════════════════════════════════════


class _FakeConn:
    def execute(self, sql, params=()):
        return self

    def fetchall(self):
        return [("600519",)]      # ⚠ 必须非空，否则 :2902 会在取价前早退、测不到取价那一段

    def close(self):
        pass


def _fake_daemon(deadline=0.3):
    """一个只带 `_bounded_fetch` 真实现 + 下游记录桩的假 self（⛔ 不构造真 daemon）。"""
    calls = {"stop_loss": 0, "t3": 0}
    fake = types.SimpleNamespace()
    fake._quote_threads = []
    fake._QUOTE_THREADS_MAX = 6
    fake._QUOTE_DEADLINE_S = deadline
    fake._bounded_fetch = lambda fn, label, deadline=None: TradingDaemon._bounded_fetch(
        fake, fn, label, deadline)
    fake._check_stop_loss_portfolio_sqlite = lambda pf, price_map: calls.__setitem__(
        "stop_loss", calls["stop_loss"] + 1)
    fake._check_t3_exit = lambda: calls.__setitem__("t3", calls["t3"] + 1)
    return fake, calls


def test_stop_loss_returns_within_deadline_when_quote_hangs(monkeypatch):
    """T2：取价线程挂死 ⇒ 在截止内返回、不触碰下游；且**证明取价真的被发起过**。"""
    started = threading.Event()

    class _HangingSina:
        def __init__(self, *a, **kw):
            pass

        def get_stock_quotes(self, symbols):
            started.set()
            time.sleep(30)          # 远超 0.3s 截止
            return None

    monkeypatch.setattr(sqlite3, "connect", lambda *a, **kw: _FakeConn())
    import src.data.sources.sina_client as _sc
    monkeypatch.setattr(_sc, "SinaClient", _HangingSina)

    fake, calls = _fake_daemon(deadline=0.3)
    t0 = time.monotonic()
    TradingDaemon._check_all_stop_loss(fake)
    elapsed = time.monotonic() - t0

    assert started.wait(2.0), "防空满足：取价必须真的被发起过（否则本测试测的是空跑）"
    assert elapsed < 3.0, f"必须在截止附近返回，实测 {elapsed:.2f}s"
    assert calls["stop_loss"] == 0, "拿不到报价 ⇒ 不得进入止损判定（下游消费者不该被调用）"
    assert calls["t3"] == 0, "拿不到报价 ⇒ 也不该跑 T+3 固定卖出"


def test_stop_loss_reaches_downstream_on_happy_path(monkeypatch):
    """T2 反向（防空满足的另一半）：正常拿到报价 ⇒ **必须**走到两个下游消费者。

    ⚠ 没有这一条，上面那条「不调用下游」可能只是因为它在别处早退了。
    """
    class _OkSina:
        def __init__(self, *a, **kw):
            pass

        def get_stock_quotes(self, symbols):
            import pandas as pd
            return pd.DataFrame([{"code": "600519", "price": 100.0, "prev_close": 99.0}])

    monkeypatch.setattr(sqlite3, "connect", lambda *a, **kw: _FakeConn())
    import src.data.sources.sina_client as _sc
    monkeypatch.setattr(_sc, "SinaClient", _OkSina)

    fake, calls = _fake_daemon(deadline=5.0)
    TradingDaemon._check_all_stop_loss(fake)
    assert calls["stop_loss"] == 2, "两个组合各判一次（main_paper + portfolio_2）"
    assert calls["t3"] == 1, "正常路径必须走到 T+3 卖出检查"


# ══════════════════════════════════════════════════════════════════════════════
# 自证：上面两条判据在【改前版本】上必须红
#   ⚠⚠ 钉死【改前那次 HEAD】的 sha，⛔ **绝不用 `HEAD`** —— 一旦提交，`HEAD` 就是修好的版本，
#      喂靶会**静默失效却看起来在工作**（`PLAN-TICK-NET-FIX.md` §4 逐字警告过）。
#   ⚠ 靶源用 `git show <sha>:<path>` 落**临时目录**，⛔ 绝不改生产文件（本仓铁律）。
# ══════════════════════════════════════════════════════════════════════════════

_PREFIX_REV = "9a9092522ae6fee6a6e6ca273c6c565176887d20"   # 2026-09-25 改单【前】的 HEAD


def _load_from_rev(rev, path, modname, tmp_path):
    import importlib.util
    import pathlib
    import subprocess
    import sys

    root = pathlib.Path(__file__).resolve().parent.parent
    # ⚠⚠ 必须显式 `encoding="utf-8"`：本机 locale 是 cp936，而 `text=True` 不带 encoding
    #   会按 cp936 解码 UTF-8 源文件 ⇒ 子进程 reader 线程抛 UnicodeDecodeError
    #   ⇒ **`stdout is None` 而 `returncode` 仍是 0** ⇒ 下面的 `assert returncode == 0` 放行
    #   ⇒ 崩在 `write_text(None)`。⚠ 且它是**数据/环境相关**的（同一个文件换台机器就红/绿）
    #   —— 独立对抗性复核 F1 复现过，我也复现过：
    #   `UnicodeDecodeError: 'gbk' codec can't decode byte 0x94 in position 30 ... stdout is None = True`
    #   ⛔ 别用 try/except 把它「修绿」—— 那会让这两条自证变成**真空绿**。
    r = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True,
                       text=True, encoding="utf-8", cwd=str(root))
    assert r.returncode == 0, f"拿不到 {rev}:{path} —— {r.stderr.strip()}"
    p = tmp_path / f"{modname}.py"
    p.write_text(r.stdout, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(modname, p)
    m = importlib.util.module_from_spec(spec)
    sys.modules[modname] = m
    spec.loader.exec_module(m)
    return m


def test_caller_supplies_fallbacks_so_timeout_does_not_refetch():
    """**F2 回归锁**（独立对抗性复核挖出的真缺陷）：超时时调用方必须给**兜底值**。

    机制：`_bounded_fetch` 超时返回 `None` ⇒ 若原样传下去，`should_sell` 会把 `None`
    当成「调用方没传」⇒ **回退到逐仓位自己取**（无界）⇒ 恰好在要修的失败路径上**比改前更差**
    （实测 `get_market_temperature` 被调 M 次）。
    ⇒ 两处都必须在调用点落地兜底：温度 `or "RANGING"`（= 该函数自己异常分支的返回值）、
      相对强弱 `or {}`。

    ⚠ 这里用**源码级断言**（本仓既有先例：`tests/test_get_current_price_deadline.py:179/182`
    就是这么钉接线的）—— 要在交付环境真跑这条路径，需要构造 `PaperPortfolio` + `sim_positions`
    真表；而本测试的**目的只是「兜底值还在不在」**，源码级足够且不引入 DB 依赖。
    ⛔ 若有人删掉兜底值，本测试必红（这就是它的全部价值）。
    """
    import pathlib

    src = (pathlib.Path(__file__).resolve().parent.parent
           / "src" / "agent" / "trading_daemon.py").read_text(encoding="utf-8")
    assert '"market-temperature") or "RANGING"' in src, (
        "温度的兜底值 `or \"RANGING\"` 不见了 ⇒ 超时会把 None 传下去 ⇒ should_sell 回退无界出网")
    assert '"rel-strength-batch") or {}' in src, (
        "相对强弱的兜底值 `or {}` 不见了 ⇒ 超时会把 None 传下去 ⇒ should_sell 回退无界出网")


def test_prefix_should_sell_has_no_such_kwarg(tmp_path):
    """自证 T1：改前的 `should_sell` **没有** `rel_strength_map` 形参 ⇒ 传它必 TypeError。

    ⇒ 说明 T1 测的是**真实存在的改动**，不是恒真的空断言。
    """
    m = _load_from_rev(_PREFIX_REV, "src/agent/intelligent_sell.py",
                       "_is_prefix_under_test", tmp_path)
    d = m.IntelligentSellDecider()
    d.get_relative_strength = lambda symbols: {}
    d.get_market_temperature = lambda: "RANGING"
    d.get_model_confidence = lambda symbol: None
    with pytest.raises(TypeError):
        d.should_sell("600519", 6, -1.0, "main_paper", session="normal_trading",
                      rel_strength_map={"600519": -5.0}, market_temp="BEAR")


def test_prefix_stop_loss_blocks_past_the_deadline(tmp_path, monkeypatch):
    """自证 T2：改前 `_check_all_stop_loss` **直接**调取价（无 `_bounded_fetch`）
    ⇒ 挂死时它**不会**在截止内返回 ⇒ 「elapsed < 3.0」那条断言在改前版本上为假。

    ⚠ 这里故意把挂死时间设短（1.2s）以保持测试快。
    """
    class _HangingSina:
        def __init__(self, *a, **kw):
            pass

        def get_stock_quotes(self, symbols):
            time.sleep(1.2)
            return None

    monkeypatch.setattr(sqlite3, "connect", lambda *a, **kw: _FakeConn())
    import src.data.sources.sina_client as _sc
    monkeypatch.setattr(_sc, "SinaClient", _HangingSina)

    m = _load_from_rev(_PREFIX_REV, "src/agent/trading_daemon.py",
                       "_td_prefix_under_test", tmp_path)
    fake, calls = _fake_daemon(deadline=0.3)
    t0 = time.monotonic()
    m.TradingDaemon._check_all_stop_loss(fake)
    elapsed = time.monotonic() - t0

    assert elapsed >= 1.0, (
        "自证失败：改前版本竟然也在截止内返回 ⇒ T2 那条判据恒真、守卫无效")
    assert elapsed < 3.0, "（对照：改后版本应 < 3.0s；这里只证明改前版本会越过截止）"
