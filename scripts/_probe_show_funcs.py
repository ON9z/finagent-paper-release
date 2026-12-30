# -*- coding: utf-8 -*-
"""按【函数体】打印若干行的所在函数（⛔ 不用固定窗口 —— 准则 25）。

用法：python -X utf8 scripts/_probe_show_funcs.py 文件:行 [文件:行 ...]
"""
from __future__ import annotations
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEF = re.compile(r"^(\s*)(?:async\s+)?def\s+(\w+)")


def show(spec: str) -> None:
    path, ln = spec.rsplit(":", 1)
    ln = int(ln)
    p = os.path.join(ROOT, path)
    lines = io.open(p, encoding="utf-8", errors="replace").read().split("\n")
    # 向上找最近的 def
    start = None
    for i in range(ln - 1, -1, -1):
        m = DEF.match(lines[i])
        if m:
            start = i
            indent = len(m.group(1))
            break
    if start is None:
        print(f"!! {spec} 向上找不到 def")
        return
    # 向下到下一个同/更浅缩进的 def（或文件尾）
    end = len(lines)
    for j in range(start + 1, len(lines)):
        m = DEF.match(lines[j])
        if m and len(m.group(1)) <= indent:
            end = j
            break
    print("┌" + "─" * 96)
    print(f"│ {path}:{start + 1}-{end}  （命中 {ln}）")
    for k in range(start, end):
        raw = lines[k].rstrip()
        mark = ">>" if (k + 1 == ln) else "  "
        print(f"│ {mark}{k + 1:>5} | {raw[:165]}")
    print("└" + "─" * 96)


if __name__ == "__main__":
    for s in sys.argv[1:]:
        show(s)
