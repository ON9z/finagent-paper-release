# -*- coding: utf-8 -*-
"""52 的剩余腿 + 56 条判据原文导出（供分类断言）。只读。"""
from __future__ import annotations

import json
import pathlib
import sqlite3

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
TMP = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp"

c = sqlite3.connect("file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
c.execute("PRAGMA query_only=1")
print("52 status 分布 =", c.execute('SELECT status, COUNT(*) FROM pending_orders GROUP BY status').fetchall())
print("52 created_at 范围 =", c.execute('SELECT MIN(created_at), MAX(created_at) FROM pending_orders').fetchone())
print("52 未终结（非 cancelled/filled）行数 =", c.execute(
    "SELECT COUNT(*) FROM pending_orders WHERE status NOT IN ('cancelled','filled','rejected','expired')").fetchone()[0])
c.close()

rows = json.loads((TMP / "criteria.json").read_text(encoding="utf-8"))
susp = [r for r in rows if r["bucket"] == "已挂起"]
print("\n=== 56 条判据原文 ===")
for r in susp:
    print(f"[{r['id']}]\t{('mine' if r['mine'] else 'nomine')}\t{r['crit'][:230]}")
print("\nCOUNT", len(susp), "MINE", sum(1 for r in susp if r["mine"]), "NOMINE", sum(1 for r in susp if not r["mine"]))
