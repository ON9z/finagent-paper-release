"""`A111` 验收（2026-09-29 · 常设授权 + 外部复核给的形状）。

## 缺陷本体（一手实测）

成交侧两个写者（`trading_daemon._record_trade_memory` · `async_orders._record_trade_memory`）
写 `trade_decision` 记忆时**都不带 `context`** ⇒ 该类别 81 行里 **62 行 `context = None`** ⇒
`backfill_tn_outcomes` 在**第一道守卫**（`if not isinstance(ctx, dict)`）就 `continue`
⇒ ⭐ **它们永远回填不了，学习环看不见它们**。

## ⛔ 只补一半 = 零收益（⭐ 本条的教训）

写者手上**没有** `signal_date`/`check_date`（那是**信号侧**的）⇒ 只补 `symbol`+`direction`
只会把这 62 行从【第一道】守卫挪到【第三道】⇒ **仍然被 `continue`**。
⇒ 所以锚取 **`signal_date = check_date = 成交日`**（一笔成交的 T+N 本就该从**入场**起算）。

## ⛔⛔ 而不带 `record_origin` 就是【静默双计】

`compute_tn_signal_accuracy` 逐字叫「**signal** accuracy」⇒ 只认信号侧。
成交侧一旦也能回填，同一笔交易会同时有「信号侧 `pending`」+「成交侧 `executed`」
两条**都**回填出来 ⇒ 一起进 `n_buy` ⇒ ⭐ **没有任何症状**（准则 17：半个修复比没有更误导）。
⇒ 外部复核逐字：「**任何聚合/学习必须先 partition by `record_origin`。缺这个字段的聚合=不合格。**」

⚠ 本测试**离线**（`_compute_tn_change` 被换成定值，⛔ 不碰网络）；⚠ 用**临时库**（⛔ 不碰生产库）。
"""
from __future__ import annotations

import importlib
import inspect
import json
import sqlite3
import textwrap
from datetime import date

import pytest

ROW_KEYS = ("symbol", "direction", "check_date", "signal_date")


# ───────────────────────── 一、两个写者必须带【完整】context ─────────────────────────

class _SpyMemory:
    """⭐ 替代 `AgentMemory`：只captured 参数（⚠ 两个写者都在**函数体内** import，
    所以 patch 模块属性就够 —— 这正是这里能测的原因）。"""

    captured: list = []

    def smart_remember(self, **kw):  # noqa: D102
        type(self).captured.append(kw)
        return 1


def _capture(monkeypatch, fn, *a, **kw) -> dict:
    import src.agent.memory as memmod

    _SpyMemory.captured = []
    monkeypatch.setattr(memmod, "AgentMemory", lambda *aa, **kk: _SpyMemory())
    fn(*a, **kw)
    assert _SpyMemory.captured, "⛔ 写者没调用 smart_remember（⚠ 先查是不是被内层 except 吞了）"
    got = _SpyMemory.captured[0]
    assert "context" in got and got["context"], "⛔ 没传 context ⇒ 本条没修"
    return json.loads(got["context"])


def test_sync_writer_carries_full_context(monkeypatch):
    """⭐ 主断言（同步成交侧）。"""
    from src.agent.trading_daemon import TradingDaemon

    d = TradingDaemon.__new__(TradingDaemon)
    ctx = _capture(monkeypatch, d._record_trade_memory,
                   "600519", "BUY", "momentum", "test", 10.0, 100,
                   portfolio_name="main_paper", order_id=None)
    assert all(ctx.get(k) for k in ROW_KEYS), f"⛔ 四键不全 ⇒ 仍会被第三道守卫丢：{ctx}"
    assert ctx["record_origin"] == "execution", "⛔ 没带 record_origin ⇒ 静默双计"
    assert ctx["anchor"] == "fill"


def test_async_writer_carries_full_context(monkeypatch):
    """⭐ 主断言（异步订单成交侧）—— ⚠ 它与同步侧是**同源的两个写者**，两边都要修。"""
    from src.simulation.async_orders import AsyncOrderManager

    ctx = _capture(monkeypatch, AsyncOrderManager._record_trade_memory,
                   "600519", "BUY", 100, 10.0, "main_paper", "note",
                   12345, "momentum", async_order_id=99)
    assert all(ctx.get(k) for k in ROW_KEYS), f"⛔ 四键不全：{ctx}"
    assert ctx["record_origin"] == "execution"
    assert ctx["source_signal_id"] == 12345, "⚠ 异步侧手上**有** signal_id ⇒ 应当写进去（供追溯）"


# ───────────────────────── 二、回填：写出来的 context 必须【过得了三道守卫】 ─────────────────────────

def _fresh_memory(tmp_path):
    from src.agent.memory import AgentMemory

    return AgentMemory(db_path=str(tmp_path / "am.db"))


def _insert(mem, ctx: dict | None, outcome: str, d: str | None = None) -> None:
    d = d or date.today().isoformat()
    with sqlite3.connect(mem.db_path) as c:
        c.execute(
            "INSERT INTO agent_memories(category, content, context, outcome, importance, date) "
            "VALUES('trade_decision', ?, ?, ?, 0.55, ?)",
            ("test row", json.dumps(ctx, ensure_ascii=False) if ctx is not None else None, outcome, d),
        )


def test_backfill_accepts_the_written_context(tmp_path, monkeypatch):
    """⭐ 判据：`skipped_no_ctx` 与 `skipped_missing_fields` **两个都必须为 0**。

    ⚠ 这才叫「真的过了守卫」—— 只看 `backfilled` 会被「恰好没到期」骗过去。
    """
    mem = _fresh_memory(tmp_path)
    _insert(mem, {
        "symbol": "600519", "direction": "BUY",
        "signal_date": date.today().isoformat(), "check_date": date.today().isoformat(),
        "record_origin": "execution",
    }, outcome="executed")
    monkeypatch.setattr(type(mem), "_compute_tn_change", lambda *a, **k: 0.05, raising=False)
    res = mem.backfill_tn_outcomes(horizon_days=3)
    assert res["skipped_no_ctx"] == 0, f"⛔ 仍在第一道守卫被丢：{res}"
    assert res["skipped_missing_fields"] == 0, f"⛔ 仍在第三道守卫被丢 ⇒ 就是你补的一半：{res}"
    assert res["backfilled"] == 1, f"⛔ 没回填成功：{res}"


def test_backfill_still_rejects_a_half_filled_context(tmp_path):
    """⭐ 反方向（准则 05）：**只补一半仍必须被丢** —— ⛔ 别让这道闸看起来「修好了」。"""
    mem = _fresh_memory(tmp_path)
    _insert(mem, {"symbol": "600519", "direction": "BUY"}, outcome="executed")
    res = mem.backfill_tn_outcomes(horizon_days=3)
    assert res["skipped_no_ctx"] == 0
    assert res["skipped_missing_fields"] == 1, f"⛔ 半填的没被丢 ⇒ 守卫松了：{res}"


# ───────────────────── 三、分区：信号准确率 ⛔ 不许把成交侧并进来（双计） ─────────────────────

def _sig_ctx(origin=None) -> dict:
    c = {
        "symbol": "600519", "direction": "BUY",
        "signal_date": date.today().isoformat(), "check_date": date.today().isoformat(),
        "tn_backfilled": True,
    }
    if origin:
        c["record_origin"] = origin
    return c


def test_signal_metric_does_not_double_count_execution_rows(tmp_path):
    """⭐⭐ 同一笔交易的两条记录（信号侧 + 成交侧）⇒ `n_buy` 必须只算【1】。"""
    mem = _fresh_memory(tmp_path)
    _insert(mem, _sig_ctx(), outcome="profitable")                    # 信号侧
    _insert(mem, _sig_ctx("execution"), outcome="profitable")         # 成交侧（同一笔）
    acc = mem.compute_tn_signal_accuracy(window_days=30)
    assert acc["n_buy"] == 1, f"⛔ 双计了：{acc}（⚠ 信号准确率不许并成交侧）"
    assert acc["n"] == 1


def test_execution_rows_are_still_visible_to_the_backfill(tmp_path, monkeypatch):
    """⭐ 反方向：分区**只作用于那个量具**，⛔ 不是「把成交侧整体扔掉」。"""
    mem = _fresh_memory(tmp_path)
    _insert(mem, dict(_sig_ctx("execution"), tn_backfilled=False), outcome="executed")
    monkeypatch.setattr(type(mem), "_compute_tn_change", lambda *a, **k: -0.02, raising=False)
    res = mem.backfill_tn_outcomes(horizon_days=3)
    assert res["backfilled"] == 1, f"⛔ 成交侧被整体扔掉了：{res}"
    with sqlite3.connect(mem.db_path) as c:
        got = c.execute("SELECT outcome FROM agent_memories").fetchone()[0]
    assert got == "loss", f"⛔ 回填没生效：{got}"


def test_feed__without_the_partition_it_double_counts(tmp_path):
    """⭐⭐ 喂靶（准则 10）：**把分区那一支从真源码里删掉** ⇒ 上面那条主断言必须红。

    ⚠ 做法：读**真函数源码**、删掉 `record_origin` 那一支、`exec` 出一个替身
    ⇒ ⭐ 量的是【真代码减掉那一道】，⛔ 不是复写一遍断言。
    """
    from src.agent.memory import AgentMemory

    src = textwrap.dedent(inspect.getsource(AgentMemory.compute_tn_signal_accuracy))
    assert 'ctx.get("record_origin") == "execution"' in src, (
        "⛔ 喂靶前提不成立：真源码里找不到那一支（它被改过 ⇒ 本测试要跟着改）"
    )
    # ⚠ 整支一起删：「判据」那一行 + 紧跟的 `continue`（⚠ 只删前者会留下空 `if` 体 ⇒ 语法错）
    out, i = [], 0
    lines = src.splitlines()
    while i < len(lines):
        if 'ctx.get("record_origin") == "execution"' in lines[i]:
            i += 1
            # ⚠ 判据与 `continue` 之间隔着【注释】⇒ 跳过注释/空行再找那一句
            while i < len(lines) and (not lines[i].strip() or lines[i].lstrip().startswith("#")):
                i += 1
            assert lines[i].strip() == "continue", "⛔ 形状变了：判据后面不是 continue"
            i += 1
            continue
        out.append(lines[i])
        i += 1
    no_partition = "\n".join(out)
    assert 'ctx.get("record_origin")' not in no_partition

    # ⚠ 命名空间必须是**真模块 dict 的副本**：① 那段函数要用到 `datetime`/`json`/`logger`；
    #   ⛔ 而**不能**直接在真模块 dict 上 exec（那会把替身**写回真模块** ⇒ 污染后面所有测试）
    ns: dict = dict(vars(importlib.import_module("src.agent.memory")))
    ns["__name__"] = "<feed>"
    exec(compile(no_partition, "<feed>", "exec"), ns)  # noqa: S102 — 喂靶专用
    mem = _fresh_memory(tmp_path)
    mem.compute_tn_signal_accuracy = ns["compute_tn_signal_accuracy"].__get__(mem, type(mem))

    _insert(mem, _sig_ctx(), outcome="profitable")
    _insert(mem, _sig_ctx("execution"), outcome="profitable")
    acc = mem.compute_tn_signal_accuracy(window_days=30)
    assert acc["n_buy"] == 2, f"⛔ 喂靶没红 ⇒ 那道分区是【恒真】的：{acc}"
