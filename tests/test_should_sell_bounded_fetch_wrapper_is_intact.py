# -*- coding: utf-8 -*-
r"""⭐ 闸：`should_sell` 那两个出网点的**「三样」必须同时在**（登记簿 `W7` 自标的盲区）。

## 它盯的病（⭐ 登记簿自己写下的，⛔ 不是我发现的）

`tests/test_tick_path_network_registry.py:87-91` 逐字：
> 「⚠ **本条的边界**：登记簿只按「被调叶子」判候选，**看不出有没有包 `_bounded_fetch`**
>   ⇒ 若将来有人把①的包裹去掉，本行**不会**变红，只会**静默放行**。改这里时请一并核包裹还在。」

⇒ ⭐ **而它给的处方是「改这里时三样一起核」** —— ⚠ 那是**靠记性**。
⭐ 本闸把它做成**能跑的**（本仓：**「做成判据不是记性」**）。

## ⭐⭐ 三样（`:96` 逐字，⚠ 缺一不可）

1. **`_bounded_fetch` 包裹在**（单次有调用方侧截止）
2. **守卫在**（`_rel_map is None` / `_temp_taken` ⇒ **每 tick 每组合至多 1 次**，⛔ 不是逐仓位）
3. **兜底值在**（`or {}` / **`or "RANGING"`**）

⚠⚠ **为什么 ③ 最凶**（`:1432-1437` 逐字）：不加 `"RANGING"` ⇒ 超时给 `None` ⇒ `should_sell` 视其为
「没传」⇒ **回退逐仓位自取 ⇒ 每仓位一次无界出网** ⇒ ⭐ **恰好在要修的那条失败路径上比改前更差** ✓

## ⚠ 为什么用 `ast` 而不是 grep

⭐ `_bounded_fetch` 是**调用嵌套**（`... or (...) or {}`），⚠ 而字符串搜索分不清「包在外面」与
「写在旁边」⇒ ⭐ 本仓既有判据：**作用域/归属一律用 `ast`** ✓

⚠ 只读源码；⛔ 不起 daemon、⛔ 不碰库、⛔ 不碰网络。
"""
from __future__ import annotations

import ast
import pathlib

import pytest

SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "agent" / "trading_daemon.py"


def _tree():
    return ast.parse(SRC.read_text(encoding="utf-8"))


def _assigns(tree) -> dict:
    """名字 → 赋值表达式（⚠ 只取顶层 Name 目标的 `ast.Assign`）。"""
    out = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 \
                and isinstance(n.targets[0], ast.Name):
            out.setdefault(n.targets[0].id, []).append(n.value)
    return out


def _is_bounded_call(node) -> bool:
    """⭐ 这个表达式**是不是** `self._bounded_fetch(...)`（⚠ 允许被 `or` 兜底包着）。"""
    if isinstance(node, ast.BoolOp):                 # ⚠ `_bounded_fetch(...) or 兜底`
        node = node.values[0]
    if not isinstance(node, ast.Call):
        return False
    f = node.func
    return isinstance(f, ast.Attribute) and f.attr == "_bounded_fetch"


def _fallback(node):
    """⭐ 取 `or` 的兜底操作数（⚠ 没有就返回 None）。"""
    if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
        return node.values[-1]
    return None


def test_rel_strength_point_has_all_three():
    """⭐ 取数点 ①：`_rel_map` = `_bounded_fetch(...) or {}`，且**有 `_rel_map is None` 守卫**。"""
    t = _tree()
    vals = _assigns(t).get("_rel_map") or []
    assert vals, "⛔ 找不到 `_rel_map` 的赋值 ⇒ 这段被重写了，⛔ 本闸的靶没了（⚠ 不是「通过」）"
    assert any(_is_bounded_call(v) for v in vals), (
        "⛔ `_rel_map` 不再是 `_bounded_fetch(...)` 包裹的 ⇒ ⭐ 单次出网**没有调用方侧截止**了\n"
        "   （⚠ 登记簿 `:87-88` 逐字：拆了包裹它**不会红、只会静默放行** —— 本闸就是来补这一刀）")
    assert any(_fallback(v) is not None for v in vals), \
        "⛔ `_bounded_fetch(...)` 后面少了兜底（`or {}`）⇒ 超时会给 None"
    src = SRC.read_text(encoding="utf-8")
    assert "if _rel_map is None:" in src, (
        "⛔ 少了 `_rel_map is None` 守卫 ⇒ ⭐ 退化成**逐仓位**取数 ⇒ 会把全局额度吃光\n"
        "   （⚠ `:1412-1414` 逐字：风控通道的取数会被闸门直接拒绝）")


def test_market_temperature_point_has_all_three():
    """⭐ 取数点 ②：`_temp_v` = `_bounded_fetch(...) or "RANGING"`，且**有 `_temp_taken` 守卫**。"""
    t = _tree()
    vals = _assigns(t).get("_temp_v") or []
    assert vals, "⛔ 找不到 `_temp_v` 的赋值"
    assert any(_is_bounded_call(v) for v in vals), "⛔ `_temp_v` 不再走 `_bounded_fetch`"
    fb = [ _fallback(v) for v in vals if _fallback(v) is not None ]
    assert fb, (
        "⛔ **少了兜底值** —— ⚠⚠ 这是最凶的一样：超时给 None ⇒ `should_sell` 视其为「没传」\n"
        "   ⇒ **回退逐仓位自取 ⇒ 每仓位一次无界出网** ⇒ 恰好在要修的失败路径上比改前更差（`:1432-1437`）")
    # ⭐ 兜底必须是【非空】的（⚠ `or ""` / `or None` 等于没兜）
    for f in fb:
        if isinstance(f, ast.Constant):
            assert f.value not in (None, ""), \
                "⛔ 兜底值被换成了空值（%r）⇒ ⭐ 形式上「有 or」，实际仍会回退自取" % (f.value,)
    src = SRC.read_text(encoding="utf-8")
    assert "if not _temp_taken:" in src, "⛔ 少了 `_temp_taken` 守卫 ⇒ 退化成逐仓位取温度"


def test_should_sell_really_receives_them():
    """⭐⭐ **反向**：那两个值必须**真的传进** `should_sell` —— ⛔ 否则「取了不用」也算不上接好。

    ⚠ 少了这一条：一个**只取不传**的实现会让上面两条全绿 ✓
    """
    t = _tree()
    calls = [n for n in ast.walk(t)
             if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and n.func.attr == "should_sell"]
    assert calls, "⛔ 找不到 `should_sell(...)` 调用点（⚠ 本闸的靶没了 ⇒ ⛔ 不是「通过」）"
    kw = {k.arg for c in calls for k in c.keywords if k.arg}
    for need in ("rel_strength_map", "market_temp"):
        assert need in kw, (
            "⛔ `should_sell` 没收到 %s ⇒ ⭐ 它会**回退自己取**（无界出网）—— 那两个 `_bounded_fetch` 白做了" % need)
