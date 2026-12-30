# -*- coding: utf-8 -*-
"""`index_daily` 被「退化快照」覆盖的守卫（2026-09-19 定位并修）。

## 缺陷（实测根因）

`sina_client.get_index_quotes()` 是**实时快照**，对**指数**_它根本没有「今开/最高/最低」_。
实测返回（2026-09-19 20:2x）：

    code 000300   open=4460.1557  prev_close=4460.1557  high=low=price=4507.3926
    code 000001   open=3875.6044  prev_close=3875.6044  high=low=price=3911.8714
                  └── open == prev_close ──┘            └── high == low == price ──┘

而 `src/data/pipeline.py` 的指数步骤把这四列**直接覆盖**进 `index_daily`
⇒ **把 `fetch_index_daily`(akshare) 写对的真 OHLC 盖掉**。
实测后果：**2026-08/09 共 93 行**变成 `open=前收 · high=low=close`（振幅信息全丢），
涉及 `000001/000016/000300/000688/000852/399001/399006` 等主要指数。

## 守卫

断言源码里**不再存在**「无条件把快照的 open/high/low/pre_close 赋给 existing_daily」
这种写法。用 **AST 判类别**（不看字面拼写）：只允许这类赋值出现在
`if not existing_daily.<同名字段>` 或 `if not _degraded` 之类的**条件**里。
"""
from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "data" / "pipeline.py"
GUARDED_FIELDS = {"open", "high", "low", "pre_close"}


def _is_existing_daily_assign(node: ast.AST) -> set[str]:
    """该节点是否是 `existing_daily.<field> = ...`；是则返回涉及的目标字段名。"""
    if not isinstance(node, ast.Assign):
        return set()
    out = set()
    for t in node.targets:
        if (isinstance(t, ast.Attribute) and t.attr in GUARDED_FIELDS
                and isinstance(t.value, ast.Name) and t.value.id == "existing_daily"):
            out.add(t.attr)
    return out


def _walk_guarded(tree: ast.AST):
    """产出 (字段, 是否处在「带条件的保护块」里)。"""
    def visit(node, guard_depth: int):
        if isinstance(node, ast.If):
            # 只要这一层 If 的测试里提到这些保护词，就认为该子树受保护
            test_src = ast.unparse(node.test)
            guarded = ("_degraded" in test_src) or ("existing_daily" in test_src)
            for ch in node.body:
                yield from visit(ch, guard_depth + (1 if guarded else 0))
            for ch in node.orelse:
                yield from visit(ch, guard_depth)
            return
        fields = _is_existing_daily_assign(node)
        if fields:
            for f in fields:
                yield f, guard_depth > 0
        for ch in ast.iter_child_nodes(node):
            yield from visit(ch, guard_depth)

    yield from visit(tree, 0)


def test_no_unguarded_clobber_of_ohlc_from_realtime_quote():
    """**核心守卫**：不得无条件用快照值覆盖 existing_daily 的 OHLC。

    这条在**修复前会 FAIL** —— 原代码是四行裸赋值
    （`existing_daily.open = float(row.get("open", 0))` …）。
    """
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    bad = [f for f, guarded in _walk_guarded(tree) if not guarded]
    assert not bad, (
        f"发现**无条件**用快照覆盖 existing_daily 的字段: {sorted(set(bad))} —— "
        f"指数快照没有真 OHLC，覆盖会盖掉 akshare 写对的数据（2026-08/09 那 93 行）"
    )


def test_guard_would_catch_the_old_code():
    """**已知坏版本自证**：把修复前的四行喂给同一套 AST 判据，必须报出来。

    否则这条守卫是装饰性的（`work-style-guard-must-fail-on-known-bad`）。
    """
    old = (
        "def f(row, existing_daily):\n"
        '    existing_daily.open = float(row.get("open", 0))\n'
        '    existing_daily.high = float(row.get("high", 0))\n'
        '    existing_daily.low = float(row.get("low", 0))\n'
        '    existing_daily.pre_close = float(row.get("prev_close", 0))\n'
    )
    bad = [f for f, guarded in _walk_guarded(ast.parse(old)) if not guarded]
    assert set(bad) == GUARDED_FIELDS, f"守卫抓不到已知坏版本（只抓到 {bad}）"
