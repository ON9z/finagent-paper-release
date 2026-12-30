# -*- coding: utf-8 -*-
"""打印指定 id 状态格的最新尾段（⚠ 追加式日志 ⇒ 最新判定在右端；窗口 ≠ 全文，只用于定位卡点）。"""
from __future__ import annotations

import sys

sys.path.insert(0, r"C:/Users/<USER>/finagent/scripts")
import backlog_status as m  # noqa: E402

want = [a for a in sys.argv[1:] if not a.startswith("--")]
d = m.parse()
idx = {}
for sec in d["sections"]:
    for it in sec["items"]:
        idx.setdefault(it["id"], it)
for w in want:
    it = idx.get(w)
    if it is None:
        print(f"##### {w}  MISS")
        continue
    st = it.get("status", "") or ""
    print(f"##### {w}  lead={m._lead_mark(st)!r} done={it.get('done')} len={len(st)}")
    print(st[-1400:])
    print()
