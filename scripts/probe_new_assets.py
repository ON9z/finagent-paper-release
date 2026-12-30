# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 新资产探查：⭐ 集合竞价 + 新闻情绪（⚠ 补盲区 #6 与 #8）。"""
from __future__ import annotations

import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)

print("══ ⭐ observation_auction（集合竞价 · 70,900 行）══")
cols = [c[1] for c in conn.execute("PRAGMA table_info(observation_auction)")]
print("  列：%s" % ",".join(cols))
print("  日期范围：%s" % str(list(conn.execute(
    "SELECT MIN(date), MAX(date) FROM observation_auction"))[0]))
print("  样例：")
for r in conn.execute("SELECT * FROM observation_auction LIMIT 3"):
    print("     %s" % str(r)[:220])
print("  ⭐ 每日条数（前 5 日）：")
for r in conn.execute("SELECT date, COUNT(*) FROM observation_auction "
                      "GROUP BY date ORDER BY date DESC LIMIT 5"):
    print("     %s ⇒ %d" % r)
print()

print("══ ⭐ news_articles（新闻 · 3,684 行）══")
cols = [c[1] for c in conn.execute("PRAGMA table_info(news_articles)")]
print("  列：%s" % ",".join(cols))
print("  日期范围（按 id 或 ts）：")
try:
    print("     %s" % list(conn.execute("SELECT MIN(ts), MAX(ts) FROM news_articles"))[0])
except Exception as e:
    print("     ⚠ %s" % str(e)[:60])
for r in conn.execute("SELECT id, source, title FROM news_articles LIMIT 5"):
    print("     %s | %s | %s" % (r[0], r[1], str(r[2])[:75]))
print()

print("══ ⭐ news_sentiments（情绪 · 3,684 行）══")
cols = [c[1] for c in conn.execute("PRAGMA table_info(news_sentiments)")]
print("  列：%s" % ",".join(cols))
for r in conn.execute("SELECT article_id, sentiment_score, sentiment_label, "
                      "substr(keywords_json,1,90) FROM news_sentiments LIMIT 5"):
    print("     %s | score=%s | %s | %s" % r)
print("  ⭐ 情绪分布：")
for r in conn.execute("SELECT sentiment_label, COUNT(*), AVG(sentiment_score) "
                      "FROM news_sentiments GROUP BY sentiment_label"):
    print("     %s ⇒ %d 条 · 均分 %.3f" % r)
print()

print("══ ⭐ observation_factor_pnl（因子 PnL · 31,281 行）══")
cols = [c[1] for c in conn.execute("PRAGMA table_info(observation_factor_pnl)")]
print("  列：%s" % ",".join(cols))
print("  日期范围：%s" % str(list(conn.execute(
    "SELECT MIN(date), MAX(date) FROM observation_factor_pnl"))[0]))
print("  ⭐ 因子清单（前 20）：")
for r in conn.execute("SELECT factor, COUNT(*) FROM observation_factor_pnl "
                      "GROUP BY factor ORDER BY COUNT(*) DESC LIMIT 20"):
    print("     %-30s %d" % r)
conn.close()
