# -*- coding: utf-8 -*-
"""回归锁：`factor_hypotheses.components` 的**落盘形状 vs 内存合同**（2026-11-05 修）

## 这个 bug 的实测形状（⛔ 推想）

`logs/factor_researcher.log` 里 `TypeError: string indices must be integers, not 'str'`
出现 **5 次**，而 rc=0 的日子也有一半 ⇒ 它不是「一直坏」，而是**只在某一条路径上坏**：

* **落盘**：`_backtest_and_record` 写的是 `json.dumps({"components": [...], "weights": [...]})`
  （`src/agent/factor_researcher.py` 的 `:615-616` / `:725-726`）；
* **内存合同**：`FactorBacktester.backtest_composite(components: list[dict], weights: list[int])`；
* 旧 `_load_past` 把整列**原样**交出去 ⇒ `_screening` 里 `for x in p_["components"]`
  迭代的是 **dict 的键（str）** ⇒ `x["factor"]` 抛 TypeError。
* 只有「本轮提的是**组合**假设」时才走到那段 ⇒ 约半数运行整批崩。

## 判据（双向，准则 05）

* 坏样本（落盘形状 = dict 包装）**必须**解包成 `list[dict]`，且**必须**能跑通旧崩溃表达式；
* 好样本（已经是 `list[dict]`）**必须**原样通过 —— 防「修复」把正常行改成 None；
* 认不出的形状**必须**变成 None 且**出声**（⛔ 静默放行 = 无闸门）。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _conn_with(comp_value):
    """建一个只有 factor_hypotheses 的内存库，塞一行 components=comp_value。"""
    c = sqlite3.connect(":memory:")
    c.execute(
        "CREATE TABLE factor_hypotheses (id INTEGER PRIMARY KEY, name TEXT, factor TEXT,"
        " params TEXT, components TEXT, direction TEXT, horizon_days INTEGER, status TEXT)"
    )
    c.execute(
        "INSERT INTO factor_hypotheses VALUES (1,'组合甲','composite','{}',?,'high',5,'pending')",
        (comp_value,),
    )
    c.commit()
    return c


def _load_past(c):
    from src.agent.factor_researcher import _load_past as f
    return f(c)


# ── 主判据：落盘形状（dict 包装）必须解包 ──────────────────────────────────
def test_disk_shape_is_unwrapped_to_list_of_dict():
    comps = [{"factor": "ret", "params": {"days": 20}},
             {"factor": "turnover_avg", "params": {"days": 5}}]
    c = _conn_with(json.dumps({"components": comps, "weights": [1, -1]}, ensure_ascii=False))
    row = _load_past(c)[0]
    assert isinstance(row["components"], list), "⛔ dict 包装没解包 ⇒ 下游会把键当分量"
    assert row["components"] == comps, "⛔ 解包后内容变了"


def test_the_old_crash_expression_now_runs():
    """⭐ 拿**已知会崩的那一行表达式**喂一遍 —— 它必须不再抛。"""
    comps = [{"factor": "ret", "params": {"days": 20}},
             {"factor": "turnover_avg", "params": {"days": 5}}]
    c = _conn_with(json.dumps({"components": comps, "weights": [1, 1]}, ensure_ascii=False))
    row = _load_past(c)[0]
    _key = lambda t: json.dumps(t, sort_keys=True, default=str)   # noqa: E731
    sig = sorted(((x["factor"], (x.get("params") or {})) for x in row["components"]),
                 key=_key)                                            # 旧代码在这一行抛 TypeError
    assert sig == [("ret", {"days": 20}), ("turnover_avg", {"days": 5})]


# ── 反向：好样本不许被改（准则 05：放松方向也要能变红）────────────────────
def test_bare_list_passes_through_unchanged():
    comps = [{"factor": "ret", "params": {"days": 5}}]
    c = _conn_with(json.dumps(comps, ensure_ascii=False))
    assert _load_past(c)[0]["components"] == comps


def test_null_components_stays_none():
    c = _conn_with(None)
    assert _load_past(c)[0]["components"] is None


# ── 认不出的形状：变 None **并且**出声 ───────────────────────────────────
@pytest.mark.parametrize("bad", ['["ret", "turnover_avg"]', '"ret"', '{"weights": [1, -1]}'])
def test_unknown_shape_becomes_none_and_shouts(bad, capsys):
    c = _conn_with(bad)
    assert _load_past(c)[0]["components"] is None
    out = capsys.readouterr().out
    assert "形状不认识" in out, "⛔ 认不出的形状被**静默**处理了"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
