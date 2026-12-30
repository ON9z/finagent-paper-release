# -*- coding: utf-8 -*-
"""§16 重做的量具：按【前提句真正的结尾】切，⛔ 不按「前提：」标记切。

旧版 `_s16.collect` 从 `「前提：」` 之后开始数日期戳 ⇒ 把**前提句自己里面**的日期
（W9 的 SQL 字面量 '2026-09-11'、W41 的「用户 2026-10-07『准』」、W72 的测试读数
2026-11-02 01:07）也数成「更晚的材料」⇒ 16 条里 13 条是假阳性。

⛔ 只读。不写任何东西。
"""
from __future__ import annotations

import pathlib
import re
import sys
import types

# ⛔ 不许 `import build_premise_recheck`：那个模块 import 即整份重写报告文件。
# 只执行到 `L = []` 之前的那一段（定义区），拿到 RAWBY / SLICE / ROWS 三个对象。
_SRC = pathlib.Path(__file__).with_name("build_premise_recheck.py").read_text(encoding="utf-8")
_PREFIX = _SRC.split("\nL = []", 1)[0]
B = types.ModuleType("_bprefix")
B.__file__ = str(pathlib.Path(__file__).with_name("build_premise_recheck.py"))
exec(compile(_PREFIX, B.__file__, "exec"), B.__dict__)

_DATE = re.compile(r"20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]")


def premise_end(i: str) -> int | None:
    """返回前提句在 status 格里的【结束下标】（不含）；无「前提：」且非 SLICE ⇒ None。"""
    s = B.RAWBY[i]["status"]
    if i in B.SLICE:
        a, b = B.SLICE[i]
        k = s.find(a)
        assert k >= 0, (i, a)
        if b is None:
            return min(k + B.LIMIT, len(s))
        e = s.find(b, k)
        assert e > 0, (i, b)
        return e + len(b)
    k = s.rfind("前提：")
    if k < 0:
        return None
    seg = s[k + 3:]
    cuts = [p for p in (seg.find("；谁能解"), seg.find("；判据"), seg.find("\n")) if p > 0]
    cut = min(cuts) if cuts else B.LIMIT
    return k + 3 + min(cut, B.LIMIT)


def main() -> int:
    order = list(B.ROWS)
    print("order n =", len(order))
    rows = []
    for i in order:
        s = B.RAWBY[i]["status"]
        ps = [m.start() for m in re.finditer("前提：", s)]
        e = premise_end(i)
        if e is None:
            rows.append((i, len(ps), "—（手锚切片）", "—", "手锚", 0, ""))
            continue
        after = s[e:]
        ds = _DATE.findall(after)
        tail = after[:0]
        rows.append((i, len(ps), e, len(ds), "✔" if not ds else "⚠", len(ds), after))

    more = [r for r in rows if r[4] == "⚠"]
    print("✔ =", sum(1 for r in rows if r[4] == "✔"), " ⚠ =", len(more), " 手锚 =", sum(1 for r in rows if r[4] == "手锚"))
    print("\n=== ⚠ 名单（按【前提句结尾】切）===")
    for r in more:
        print("  %-6s dates=%d  after=%r" % (r[0], r[5], r[6][:160]))
    print("\n=== 对照：旧口径（从「前提：」标记起数）===")
    old = []
    for i in order:
        s = B.RAWBY[i]["status"]
        ps = [m.start() for m in re.finditer("前提：", s)]
        if not ps:
            continue
        k = ps[-1]
        nd = len(_DATE.findall(s[k + 3:]))
        if nd:
            old.append((i, nd))
    print("  旧口径 ⚠ 数 =", len(old), " 名单 =", [x[0] for x in old])
    print("  新口径 ⚠ 名单 =", [r[0] for r in more])
    print("  差集（旧有、新无）= ", sorted(set(x[0] for x in old) - set(r[0] for r in more)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
