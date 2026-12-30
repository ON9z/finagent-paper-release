# -*- coding: utf-8 -*-
"""按状态格长度升序，打印每条 open 的：id / 首标记 / 长度 / 尾段 / 三个判据关键字的命中数。

⚠ 只用于【定位】；分类必须回到原文（append-only ⇒ 最新块在右端）。
"""
from __future__ import annotations

import re
import sys

sys.path.insert(0, r"C:/Users/<USER>/finagent/scripts")
import backlog_status as m  # noqa: E402

TAIL = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 700
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 999
SKIP = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].isdigit() else 0

KEYS = ["判据", "可复跑", "python -X utf8", "SELECT", "归用户", "待裁", "等条件", "卡点", "前提", "等你"]

d = m.parse()
rows = []
for sec in d["sections"]:
    for it in sec["items"]:
        st = it.get("status", "") or ""
        if it.get("done") or it.get("status_from") != "header":
            continue
        rows.append((len(st), it["id"], m._lead_mark(st), st))
rows.sort()
for n, (ln, iid, lead, st) in enumerate(rows):
    if n < SKIP or n >= SKIP + LIMIT:
        continue
    hits = " ".join(f"{k}={st.count(k)}" for k in KEYS if st.count(k))
    print(f"===== [{n+1}/{len(rows)}] {iid} lead={lead!r} len={ln}")
    print(f"  命中: {hits}")
    print(st[-TAIL:])
    print()
