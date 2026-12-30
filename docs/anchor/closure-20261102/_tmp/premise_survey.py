# -*- coding: utf-8 -*-
"""Survey: for each of the 77 open items, list EVERY segment containing a premise marker.

⛔ 不改账本。只读 + 打印，不截断（每条的全部候选原样贴出）。
"""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
d = json.loads((ROOT / "docs/anchor/closure-20261102/_tmp/open77_raw.json").read_text(encoding="utf-8"))

MARK = re.compile(r"前提|先决|前置|等条件|卡在|卡点|阻塞|要等|依赖|受制于|等（|等\(")
SPLIT = re.compile(r"[。；\n]")

rows = []
for r in d:
    text = "\n".join(r["cells"])
    segs = [s.strip() for s in SPLIT.split(text) if s.strip()]
    hits = [s for s in segs if MARK.search(s)]
    rows.append((r["id"], len(text), len(segs), len(hits), hits))

print(f"{'id':6} {'chars':>7} {'segs':>5} {'hits':>5}")
nz = 0
for i, c, s, h, _ in rows:
    print(f"{i:6} {c:7d} {s:5d} {h:5d}")
    nz += 1 if h else 0
print(f"\n有前提标记的条数 {nz} / {len(rows)}；无标记 {len(rows)-nz}：",
      [i for i, c, s, h, _ in rows if h == 0])
