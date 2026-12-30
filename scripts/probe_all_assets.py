# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 盘点 FinAgent 全部数据资产（⚠ 找可补盲区的源）。"""
from __future__ import annotations

import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
names = [r[0] for r in conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
print("══ ⭐ 全部 %d 张表（⚠ 按行数降序 · 标出我【用过】的）══" % len(names))
USED = {"futures_daily", "index_daily", "fund_daily", "bond_daily",
        "futures_member_ranking", "northbound_flow", "margin_trading",
        "stock_daily", "limitup_pool_ths", "block_trades", "analyst_rating"}
rows = []
for t in names:
    try:
        n = list(conn.execute("SELECT COUNT(*) FROM %s" % t))[0][0]
        cols = [c[1] for c in conn.execute("PRAGMA table_info(%s)" % t)]
    except Exception:
        continue
    rows.append((t, n, cols))
rows.sort(key=lambda r: -r[1])
for t, n, cols in rows[:50]:
    mark = "⭐用过" if t in USED else "      "
    print("  %s %-34s %10d  %s" % (mark, t, n, ",".join(cols[:6])))
print()
print("══ ⭐【我没用过】且行数大的表 ══")
un = [(t, n, cols) for t, n, cols in rows if t not in USED]
un.sort(key=lambda r: -r[1])
for t, n, cols in un[:28]:
    print("  ⭐ %-34s %10d  %s" % (t, n, ",".join(cols[:7])))
print()
# ⭐ 搜可能含分钟/tick/外盘/宏观的表
import re
pat = re.compile(r"(min|tick|1m|5m|intraday|bar|foreign|global|macro|usd|fx|"
                 r"lme|comex|cbot|oil|inventory|warehouse|basis|spread)", re.I)
hits = [t for t in names if pat.search(t)]
print("══ ⭐ 名字含 分钟/tick/外盘/宏观/库存 的表（%d 张）══" % len(hits))
for t in hits:
    try:
        n = list(conn.execute("SELECT COUNT(*) FROM %s" % t))[0][0]
        cols = [c[1] for c in conn.execute("PRAGMA table_info(%s)" % t)]
    except Exception:
        continue
    print("  ⭐ %-34s %10d  %s" % (t, n, ",".join(cols[:7])))
conn.close()
