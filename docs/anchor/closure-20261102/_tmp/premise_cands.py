# -*- coding: utf-8 -*-
"""Print every premise-marker segment, per item, in full (⛔ 不截断)。"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
d = json.loads((ROOT / "docs/anchor/closure-20261102/_tmp/open77_raw.json").read_text(encoding="utf-8"))
MARK = re.compile(r"前提|先决|前置|等条件|卡在|卡点|阻塞|要等|依赖|受制于|等（|等\(|⛔ *等|⏳")
SPLIT = re.compile(r"[。；\n]")

only = sys.argv[1:] or None
for r in d:
    if only and r["id"] not in only:
        continue
    text = "\n".join(f"[cell{j}] " + c for j, c in enumerate(r["cells"]))
    segs = [s.strip() for s in SPLIT.split(text) if s.strip()]
    print("\n" + "#" * 100)
    print(f"# id={r['id']} line={r['line_no']} sec={r['section']}")
    print("#" * 100)
    for s in segs:
        if MARK.search(s):
            print("  · " + s)
