# -*- coding: utf-8 -*-
"""打印某条 open 项状态格里【最后一笔】的头部 + 是否存在 2026-11-02 之后的用户裁决标记。

只读。用法: python -X utf8 _tmp/last_block.py A56 A68 ...
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
d = json.loads((ROOT / "docs/anchor/closure-20261102/_tmp/open77_raw.json").read_text(encoding="utf-8"))
m = {r["id"]: r for r in d}

# 最后一块的分界：状态格里以 “⭐⭐” 或 “⭐ 20xx-” 开头的最近一个标记
BOUND = re.compile(r"(?=⭐{2,}[^\n]{0,40}20\d\d-\d\d-\d\d|(?<!\S)⭐ 20\d\d-\d\d-\d\d)")


def last_block(s: str) -> str:
    pos = [mm.start() for mm in BOUND.finditer(s)]
    if not pos:
        return s[-300:]
    return s[pos[-1]:]


for i in sys.argv[1:]:
    r = m.get(i)
    if not r:
        print(f"[{i}] NOT-OPEN")
        continue
    lb = last_block(r["status"])
    print("=" * 88)
    print(f"id={i}  line={r['line_no']}  status_chars={len(r['status'])}  last_block_chars={len(lb)}")
    print("LAST:", lb[:260].replace("\n", " "))
    # 本格内是否出现「用户裁决/用户裁/用户 2026-11-02」
    hits = re.findall(r"用户[^\n。；]{0,20}(?:裁决|裁|点头)", r["status"])
    print("用户裁类标记数:", len(hits), "| 例子:", hits[-3:])
    print("含 2026-11-02 用户:", "2026-11-02" in r["status"] and "用户" in r["status"])
