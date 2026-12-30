# -*- coding: utf-8 -*-
"""探查 futures_member_ranking（⚠ 1,600 万行 · 从未用过）。"""
from __future__ import annotations

import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
print("══ futures_member_ranking 覆盖 ══")
print("  日期范围 =", list(conn.execute(
    "SELECT MIN(trade_date), MAX(trade_date) FROM futures_member_ranking"))[0])
print("  交易所 =", [r[0] for r in conn.execute(
    "SELECT DISTINCT exchange FROM futures_member_ranking")])
print("  rb 合约数 =", list(conn.execute(
    "SELECT COUNT(DISTINCT instrument) FROM futures_member_ranking "
    "WHERE instrument LIKE 'rb%'"))[0][0])
print("  rb 合约 =", [r[0] for r in conn.execute(
    "SELECT DISTINCT instrument FROM futures_member_ranking "
    "WHERE instrument LIKE 'rb%' ORDER BY instrument LIMIT 12")])
print()
d = list(conn.execute(
    "SELECT MAX(trade_date) FROM futures_member_ranking "
    "WHERE instrument LIKE 'rb%'"))[0][0]
ins = list(conn.execute(
    "SELECT instrument FROM futures_member_ranking WHERE trade_date=? "
    "AND instrument LIKE 'rb%' LIMIT 1", (d,)))[0][0]
print("══ %s · %s 的会员排名（⚠ 前 4 名）══" % (d, ins))
for rt in ("LONG", "SHORT", "VOLUME"):
    print("  ── %s ──" % rt)
    for r in conn.execute(
            "SELECT rank, broker, qty, qty_change FROM futures_member_ranking "
            "WHERE instrument=? AND trade_date=? AND ranking_type=? "
            "ORDER BY rank LIMIT 4", (ins, d, rt)):
        print("     #%-3s %-16s qty=%-10s 变化=%s" % r)
print()
# ⭐ 总持仓（⚠ 用 sum(qty) 近似）
print("══ ⭐ 前 20 会员的多空合计（⚠ %s）══" % ins)
for rt in ("LONG", "SHORT"):
    tot = list(conn.execute(
        "SELECT SUM(qty) FROM futures_member_ranking WHERE instrument=? "
        "AND trade_date=? AND ranking_type=? AND rank<=20", (ins, d, rt)))[0][0]
    print("     %-6s 前20名合计 = %s" % (rt, tot))
print()
# ⭐ 可用的品种数（⚠ 判覆盖）
print("══ ⭐ 品种覆盖（⚠ 按 instrument 前 2 字母聚合）══")
rows = list(conn.execute(
    "SELECT substr(instrument,1,2) AS v, COUNT(DISTINCT instrument) AS n, "
    "COUNT(*) AS c FROM futures_member_ranking GROUP BY v "
    "ORDER BY c DESC LIMIT 20"))
for v, n, c in rows:
    print("     %-4s 合约数=%-4s 行数=%s" % (v, n, c))
conn.close()
