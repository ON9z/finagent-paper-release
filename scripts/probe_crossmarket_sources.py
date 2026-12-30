# -*- coding: utf-8 -*-
"""探查跨市场源（⚠ 库里的 80+ 张日频表）。"""
from __future__ import annotations

import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
names = [r[0] for r in conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
# ⭐ 找含 date 列的表
cands = []
for t in names:
    try:
        cols = [c[1].lower() for c in conn.execute("PRAGMA table_info(%s)" % t)]
    except Exception:
        continue
    if not cols:
        continue
    has_date = any("date" in c or c in ("dt", "day") for c in cols)
    if not has_date:
        continue
    n = list(conn.execute("SELECT COUNT(*) FROM %s" % t))[0][0]
    if n < 200:
        continue
    cands.append((t, n, cols))
print("══ ⭐ 含日期列且行数 ≥200 的表（%d 张）══" % len(cands))
print("  %-34s %10s  %s" % ("表", "行数", "关键列"))
print("  " + "-" * 100)
for t, n, cols in sorted(cands, key=lambda x: -x[1])[:45]:
    key = [c for c in cols if any(k in c for k in
           ("date", "close", "open", "code", "symbol", "index", "value"))][:6]
    print("  %-34s %10d  %s" % (t, n, ",".join(key)))
conn.close()
