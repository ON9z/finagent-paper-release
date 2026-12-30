# -*- coding: utf-8 -*-
"""「取数失败」与「取回空」必须【不同形】—— 三个 tqsdk 采集脚本的回归守卫。

## 病灶（同一个类，四处实例）

这四个文件原本都把 `rows = []` **同时**用在两条不同的通路：

    except Exception:  rows = []      # ① 源抛异常 —— 我们失败了
    rows = fetch(...)  → []           # ② 源正常返回、但这一段没有数据

⇒ 下游**无法分辨**「源坏了」和「源说没有」。最贵的坏法是：脚本最后打印
`✅ 完成: N 根`（N=0 时也一模一样）而退出码恒为 0 ⇒ **静默**。

## 判据（双向夹逼，⛔ 不是单向）

- **既有品种**（库里已有行）取回空 / 抛异常 ⇒ **异常**，退出码非 0；
- **库里本来没有**的品种取回空 ⇒ **正常**（新品种未挂牌）。

⚠ 单向断言（"看到空就报"）在**放松**方向失明：它会把正常的新品种也报成故障，
于是没人再信它 —— 那是本项目记过的「守卫在放松方向失明」。

## 本测试⛔ 不碰网络、⛔ 不碰生产库

全部用 monkeypatch 替换掉 `_build_api` / `_existing_counts` / `_write` / `fetch_block` /
`_load_env` / `discover`，库用 `tmp_path` 建临时文件，`tqsdk` 用假模块顶替。
"""
from __future__ import annotations

import datetime as _dt
import sqlite3
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT, ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


# ────────────────────────── 一、src/data/market/futures_daily.py ──────────────────────────


def _fd():
    import src.data.market.futures_daily as F
    return F


def _arm_fd(monkeypatch, fetch_result, have):
    """把 futures_daily 接到一个【不落库、不联网】的假环境上。返回 (F, 写库调用表)。"""
    F = _fd()
    calls: list = []
    monkeypatch.setattr(F, "_build_api", lambda: object())
    monkeypatch.setattr(F, "_existing_counts", lambda: dict(have))
    monkeypatch.setattr(F, "_write",
                        lambda symbol, exchange, name, rows: (calls.append((symbol, len(rows)))
                                                              or len(rows)))

    def _fetch(api, kq):
        if isinstance(fetch_result, Exception):
            raise fetch_result
        return fetch_result

    monkeypatch.setattr(F, "_fetch_symbol", _fetch)
    monkeypatch.setattr(F.time, "sleep", lambda *_a: None)   # 去掉重试等待
    return F, calls


def test_fd_empty_for_existing_symbol_is_anomaly(monkeypatch):
    """既有品种取回空 ⇒ 必须记为异常（这是 ② 那条通路不再是"正常"的证明）。"""
    F, calls = _arm_fd(monkeypatch, [], {"IF": 1000})
    F.update(["IF"])
    an = F._LAST_ANOMALIES
    assert an["empty_known"] == ["IF"], an
    assert an["failed"] == [], an
    assert all(isinstance(v, int) for v in F.update(["IF"]).values())


def test_fd_exception_does_not_write(monkeypatch):
    """抛异常 ⇒ 记为失败，且 ⛔ 一行都不许写（0 行不能冒充"今天没数据"）。"""
    F, calls = _arm_fd(monkeypatch, RuntimeError("auth boom"), {"IF": 1000})
    F.update(["IF"])
    an = F._LAST_ANOMALIES
    assert [s for s, _ in an["failed"]] == ["IF"], an
    assert calls == [], f"异常路径不该写库, 实际 {calls}"


def test_fd_empty_for_unknown_symbol_is_normal(monkeypatch):
    """⭐ 反向夹逼：库里本来没有的品种取回空 ⇒ ⛔ 不算异常（新品种未挂牌）。"""
    F, _ = _arm_fd(monkeypatch, [], {})
    F.update(["IF"])
    an = F._LAST_ANOMALIES
    assert an["failed"] == [] and an["empty_known"] == [], an


def test_fd_good_data_is_clean_and_writes(monkeypatch):
    """有数据 ⇒ 无异常，且确实走了写库路径（证明前两条不是因为"什么都没跑"才绿的）。"""
    F, calls = _arm_fd(monkeypatch, [("2026-09-30", 1.0, 2.0, 1.0, 2.0, 3.0, 4.0, 5.0)], {"IF": 1})
    F.update(["IF"])
    an = F._LAST_ANOMALIES
    assert an["failed"] == [] and an["empty_known"] == [], an
    assert calls == [("IF", 1)], calls


def test_fd_main_exit_codes(monkeypatch):
    """CLI 的「明确报错」出口：坏样本 rc!=0，好样本 rc==0。"""
    F_ = _fd()
    monkeypatch.setattr(sys, "argv", ["futures_daily"])

    _arm_fd(monkeypatch, [], {"IF": 1000})
    assert F_.main() == 3, "既有品种取回空 ⇒ 退出码必须非 0"

    _arm_fd(monkeypatch, [("2026-09-30", 1.0, 2.0, 1.0, 2.0, 3.0, 4.0, 5.0)], {"IF": 1})
    assert F_.main() == 0, "正常 ⇒ 退出码 0"


def test_fd_anomalies_are_reset_between_calls(monkeypatch):
    """⚠ 上一次调用的异常不许残留 —— 否则下一次「干净」的运行会被误判成异常。"""
    F, _ = _arm_fd(monkeypatch, RuntimeError("boom"), {"IF": 1})
    F.update(["IF"])
    assert F._LAST_ANOMALIES["failed"], "前置：第一次必须真的异常"
    F._fetch_symbol = lambda api, kq: [("2026-09-30", 1.0, 2.0, 1.0, 2.0, 3.0, 4.0, 5.0)]
    F.update(["IF"])
    assert F._LAST_ANOMALIES == {"failed": [], "empty_known": []}, F._LAST_ANOMALIES


# ────────────────────────── 二、scripts/_tq_min_gap_pull.py ──────────────────────────


@pytest.fixture()
def gap_env(monkeypatch, tmp_path):
    """假 tqsdk + 临时分钟库；返回 (G, M, 写库调用表)。"""
    fake = types.ModuleType("tqsdk")
    fake.TqApi = type("TqApi", (), {"__init__": lambda self, *a, **k: None,
                                    "close": lambda self: None})
    fake.TqAuth = type("TqAuth", (), {"__init__": lambda self, *a, **k: None})
    monkeypatch.setitem(sys.modules, "tqsdk", fake)

    import _tq_min_gap_pull as G
    import pull_all_futures_minute as M

    db = tmp_path / "min.db"
    con = sqlite3.connect(str(db))
    con.execute("CREATE TABLE futures_minute (symbol TEXT, ts TEXT, o REAL)")
    con.execute("INSERT INTO futures_minute VALUES ('IF','2026-09-24 14:59:00',1.0)")
    con.commit()
    con.close()

    wrote: list = []
    monkeypatch.setattr(M, "DB", str(db))
    monkeypatch.setattr(M, "END", _dt.date(2026, 9, 30))
    monkeypatch.setattr(M, "_load_env", lambda: {"TQ_USER": "u", "TQ_PASSWORD": "p"})
    monkeypatch.setattr(M, "discover",
                        lambda api: [("IF", "CFFEX", "KQ.m@CFFEX.IF", "沪深300股指")])
    monkeypatch.setattr(M, "_log", lambda *_a: None)
    monkeypatch.setattr(M, "write_min",
                        lambda conn, sym, ex, name, rows: (wrote.append(len(rows))
                                                           or len(rows)))
    monkeypatch.setattr(G.time, "sleep", lambda *_a: None)
    monkeypatch.setattr(sys, "argv", ["_tq_min_gap_pull.py"])
    return G, M, wrote


def test_gap_script_exception_does_not_write(gap_env):
    """抛异常 ⇒ 退出码非 0，且 ⛔ 一行都不写。"""
    G, M, wrote = gap_env
    def _boom(*a):
        raise RuntimeError("auth boom")
    M.fetch_block = _boom
    assert G.main() == 3
    assert wrote == [], f"异常路径不该写库, 实际 {wrote}"


def test_gap_script_empty_for_existing_symbol_is_anomaly(gap_env):
    """既有品种取回空 ⇒ 退出码非 0（todo 全部来自库里已有的 symbol ⇒ 空恒为异常）。"""
    G, M, _ = gap_env
    M.fetch_block = lambda *a: []
    assert G.main() == 3


def test_gap_script_good_data_is_clean(gap_env):
    """反向夹逼：有数 ⇒ 退出码 0，且确实写了库。"""
    G, M, wrote = gap_env
    M.fetch_block = lambda *a: [("2026-09-30 14:59:00", 1.0, 2.0, 3.0)]
    assert G.main() == 0
    assert wrote == [1], wrote
