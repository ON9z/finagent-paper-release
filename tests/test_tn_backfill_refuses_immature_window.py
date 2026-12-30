"""T+N 回填：**未成熟窗口必须拒绝写标签**（错误落盘事故 · 2026-10-05）。

## 事故形状（一手实测）

`AgentMemory._compute_tn_change` 原来写成::

    exit_idx = min(horizon_days, len(closes) - 1)

当窗口内 bar 数 < ``horizon_days + 1``（**节假日缺口**）时，它把出场点**静默夹到最后
一根 bar** ⇒ 拿**更短的 horizon** 冒充 T+N，而该函数 docstring 逐字写的是
「exit 用第 **N 个交易日**收盘」。

最坏情形（长假）：窗口内只剩 **1 根** bar（signal 日）⇒ ``exit == entry`` ⇒ ``tn = 0.0%``
⇒ SELL 判 ``0.0 < 0`` **为假** ⇒ 写出【**假 loss**】，且 ``tn_backfilled=1`` ⇒ **永不重算**。

## 一手证据（两条独立通路，⛔ 非推断）

* 机制：``exit_idx = min(N, len-1)`` 读自源码。
* 生产数据：已回填行里有 **2 条**的 ``actual_change_tn`` **恰等于 T+1** 收益
  （+4.4118% / +3.4634%），与「独立取价复算」**逐位吻合到 5 位小数** —— 而这两行声明的
  horizon 是 T+3。⇒ **T+1 被记成了 T+3 的标签**，且两行都 ``tn_backfilled=1``。

## 双向夹逼（准则 05 / 10）

* 正向：未成熟 ⇒ 返回 ``None``，循环计入 ``skipped_no_data``，行**保持 pending**、
  ⛔ 不写 ``outcome`` / ``actual_change_tn`` / ``tn_backfilled``。
* 反方向：**成熟窗口必须照算**（⛔ 别把这道闸做成恒真的 ``return None``）。
* 喂靶：从**真源码**里把那道守卫换回旧公式 ⇒ 同一个桩必须真的写出假 ``loss``。

⚠ 本测试**离线**（``SinaClient`` 换成定值桩，⛔ 不碰网络）；⚠ 用**临时库**（⛔ 不碰生产库）。
⚠ 夹具日期一律**相对 ``today``** 取，⛔ 不写死 —— 否则本测试会随日期过期。
"""
from __future__ import annotations

import importlib
import inspect
import json
import sqlite3
import textwrap
from datetime import date, timedelta

import pandas as pd
import pytest

H = 3  # horizon_days（与生产一致）


def _stub_sina(n_bars: int):
    """照 `SinaClient` 的最小面：`get_stock_daily(sym, s0, e0) -> DataFrame[close]`。"""

    class _Stub:
        def __init__(self, **_kw):
            pass

        def get_stock_daily(self, _symbol, _s0, _e0):
            return pd.DataFrame({"close": [10.0 + i for i in range(n_bars)]})

    return _Stub


@pytest.fixture()
def mem(tmp_path):
    from src.agent.memory import AgentMemory

    return AgentMemory(db_path=str(tmp_path / "am.db"))


def _patch_sina(monkeypatch, n_bars: int) -> None:
    """⚠ 回填函数在**函数体内** import ⇒ 打在源模块的属性上就够。"""
    m = importlib.import_module("src.data.sources.sina_client")
    monkeypatch.setattr(m, "SinaClient", _stub_sina(n_bars))


def _seed_immature(mem, n: int, direction: str = "SELL") -> None:
    """种 n 条【已到期但窗口内没有出场 bar】的 pending 行（日期相对 today）。"""
    sig = (date.today() - timedelta(days=5)).isoformat()
    chk = (date.today() - timedelta(days=2)).isoformat()  # ≤ today ⇒ 过得了到期守卫
    with sqlite3.connect(mem.db_path) as c:
        for _ in range(n):
            c.execute(
                "INSERT INTO agent_memories(category, content, context, outcome, importance, date) "
                "VALUES('trade_decision', 'test row', ?, 'pending', 0.55, ?)",
                (json.dumps({"symbol": "600519", "direction": direction,
                             "signal_date": sig, "check_date": chk,
                             "entry_price": 0}, ensure_ascii=False), sig),
            )


def _rows(mem):
    with sqlite3.connect(mem.db_path) as c:
        return c.execute(
            "SELECT outcome, context FROM agent_memories ORDER BY id"
        ).fetchall()


# ───────────────────────── 一、纯函数：未成熟 ⇒ None；成熟 ⇒ 照算 ─────────────────────────

@pytest.mark.parametrize("n_bars", [1, 2, 3])
def test_immature_window_returns_none(mem, n_bars):
    """⭐ 主断言：bar 数 < horizon+1 ⇒ **None**（⛔ 不许夹逼出一根假的出场价）。"""
    got = mem._compute_tn_change(_stub_sina(n_bars)(), "600519",
                                 "2026-09-30", "2026-10-03",
                                 {"entry_price": 0}, H)
    assert got is None, f"⛔ 只给 {n_bars} 根 bar 却算出了 {got} ⇒ 又夹逼了"


def test_mature_window_still_computes(mem):
    """⭐ 反方向（准则 05）：`H+1` 根 bar ⇒ 必须照算，⛔ 别做成恒真的 `return None`。"""
    got = mem._compute_tn_change(_stub_sina(H + 1)(), "600519",
                                 "2026-09-30", "2026-10-03",
                                 {"entry_price": 0}, H)
    # closes = [10,11,12,13] ⇒ entry=10, exit=closes[3]=13
    assert got == pytest.approx(30.0), f"⛔ 成熟窗口算错了：{got}"


# ───────────────────────── 二、回填循环：行必须【保持 pending】且零写回 ─────────────────────────

def test_backfill_leaves_immature_rows_pending(mem, monkeypatch):
    """⭐⭐ 顾问 2026-10-05 的判据：`skipped_no_data == n` **且** 写回集合为空。"""
    _seed_immature(mem, 5)
    _patch_sina(monkeypatch, 1)  # 连假：窗口内只剩 signal 日那 1 根

    res = mem.backfill_tn_outcomes(horizon_days=H)

    assert res["skipped_no_data"] == 5, f"⛔ 没被算成「无数据」：{res}"
    assert res["backfilled"] == 0, f"⛔ 写回了！{res}"
    for outcome, ctx in _rows(mem):
        c = json.loads(ctx)
        assert outcome == "pending", f"⛔ 行被改成了 {outcome!r}（假标签已落盘）"
        assert not c.get("tn_backfilled"), f"⛔ 被标成已回填 ⇒ 永不重算：{c}"
        assert "actual_change_tn" not in c, f"⛔ 写进了 actual_change_tn：{c}"


def test_backfill_still_labels_a_mature_row(mem, monkeypatch):
    """⭐ 反方向：数据够 ⇒ 照常回填（⛔ 别把整条学习通道关掉）。"""
    _seed_immature(mem, 1)
    _patch_sina(monkeypatch, H + 1)

    res = mem.backfill_tn_outcomes(horizon_days=H)

    assert res["backfilled"] == 1, f"⛔ 成熟的也没回填：{res}"
    outcome, ctx = _rows(mem)[0]
    assert outcome == "loss", f"⛔ SELL 且 tn=+30% ⇒ 应为 loss：{outcome}"
    assert json.loads(ctx).get("tn_backfilled"), "⛔ 没标记已回填"


# ───────────────────── 三、喂靶：把守卫换回旧公式 ⇒ 必须真的写出假 loss ─────────────────────

def test_feed__without_the_guard_it_writes_a_false_loss(mem, monkeypatch):
    """⭐⭐ 准则 10：从**真源码**里把成熟度守卫换回旧的 `min()` 夹逼 ⇒ 主断言必须红。

    ⚠ 做法：读真函数源码、把守卫整块换回旧公式、`exec` 出一个替身
    ⇒ ⭐ 量的是【真代码减掉那一道】，⛔ 不是复写一遍断言。
    ⚠ 若这里是【语法级】破坏，`exec` 会直接抛 ⇒ 不会伪装成「红」。
    """
    from src.agent.memory import AgentMemory

    src = textwrap.dedent(inspect.getsource(AgentMemory._compute_tn_change))
    guard = "if len(closes) - 1 < horizon_days:"
    assert guard in src, "⛔ 喂靶前提不成立：真源码里找不到那道守卫（它被改过 ⇒ 本测试要跟着改）"

    # 整块换回旧写法：删守卫那两行 + 把 `exit_idx = horizon_days` 换回夹逼
    # ⚠ `return None` 必须**按位置**精确删（紧跟守卫判据的那一行），⛔ 别误删别的 return
    lines = src.splitlines()
    out = []
    i = 0
    while i < len(lines):
        if lines[i].strip() == guard:
            i += 1                                # 跳过守卫判据
            assert lines[i].strip() == "return None", "⛔ 形状变了：判据后面不是 return None"
            i += 1                                # 跳过它自己的 return
            continue
        out.append(lines[i].replace(
            "exit_idx = horizon_days",
            "exit_idx = min(horizon_days, len(closes) - 1)"))
        i += 1
    old = "\n".join(out)
    assert guard not in old, "⛔ 守卫没被删掉"
    assert "exit_idx = min(horizon_days, len(closes) - 1)" in old, "⛔ 没换回旧公式"

    # ⚠ 命名空间必须是**真模块 dict 的副本**：那段函数要用到 datetime/logger；
    #   ⛔ 不能直接在真模块 dict 上 exec（会把替身写回真模块 ⇒ 污染后面所有测试）
    ns: dict = dict(vars(importlib.import_module("src.agent.memory")))
    ns["__name__"] = "<feed>"
    exec(compile(old, "<feed>", "exec"), ns)  # noqa: S102 — 喂靶专用

    _seed_immature(mem, 5)
    _patch_sina(monkeypatch, 1)  # 连假：只剩 1 根 bar ⇒ exit == entry ⇒ tn = 0.0%
    mem._compute_tn_change = ns["_compute_tn_change"].__get__(mem, type(mem))

    res = mem.backfill_tn_outcomes(horizon_days=H)

    assert res["backfilled"] == 5, f"⛔ 喂靶没红 ⇒ 那道守卫是【恒真】的：{res}"
    for outcome, ctx in _rows(mem):
        c = json.loads(ctx)
        assert outcome == "loss", f"⛔ 旧代码没写出假 loss：{outcome}"
        assert c.get("actual_change_tn") == 0.0, f"⛔ 不是 0.0% 的假标签：{c}"
        assert c.get("tn_backfilled"), "⛔ 旧代码没标已回填（⇒ 就不会「永不重算」）"
