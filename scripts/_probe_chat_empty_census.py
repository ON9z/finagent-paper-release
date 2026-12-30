# -*- coding: utf-8 -*-
"""普查（**第二版**）：全仓 `.chat(` 调用点 —— 「LLM 返回空/极短串」会被**静默当成合法结果**吗？

⚠ 第一版被推翻（准则 25/29）：它用**固定 14 行窗口** + **截断**的输出判「有兜/无兜」，
  而兜底可能在窗口外 ⇒ 它产出的是**候选集，⛔ 不是计数**。实证：`briefing.py:584`
  的兜底在 `:593`（一行**注释**里也有 `.chat(`，把第一版骗了个正好）。
⇒ 本版**只做一件事：把每个调用点之后 N 行【逐字】打出来**，判读留给人（我），
  ⛔ 不输出任何「有兜/无兜」的自动结论。

用法：python -X utf8 scripts/_probe_chat_empty_census.py [--after N] [--only substring]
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
DIRS = ("src",)
CALL = re.compile(r"\.chat\(")


def iter_sites():
    for d in DIRS:
        for base, _dirs, files in os.walk(os.path.join(ROOT, d)):
            for fn in files:
                if not fn.endswith(".py"):
                    continue
                p = os.path.join(base, fn)
                try:
                    lines = io.open(p, encoding="utf-8", errors="replace").read().split("\n")
                except Exception:
                    continue
                for i, ln in enumerate(lines):
                    s = ln.strip()
                    if s.startswith("#") or s.startswith('"') or s.startswith("'"):
                        continue          # ⛔ 注释/文档字符串不是调用点
                    if "`.chat(" in ln or "有 .chat(" in ln:
                        continue
                    if CALL.search(ln):
                        yield p, i, lines


def main() -> int:
    n_after = 16
    if "--after" in sys.argv:
        n_after = int(sys.argv[sys.argv.index("--after") + 1])
    only = ""
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    n = 0
    for p, i, lines in iter_sites():
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        if only and only not in rel:
            continue
        n += 1
        print("┌" + "─" * 96)
        print(f"│ {rel}:{i + 1}")
        for j in range(i, min(len(lines), i + n_after + 1)):
            raw = lines[j].rstrip()
            if not raw.strip():
                continue
            print(f"│ {j + 1:>5} | {raw[:170]}")
        print("└" + "─" * 96)
    print(f"# 生产路径调用点 = {n}（⚠ 判读留给人，本探针⛔ 不下结论）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
