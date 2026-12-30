# -*- coding: utf-8 -*-
"""D2/D5 只读取数：llm_calls 的 origin×task 分布、announcement/briefing 失败率、minute_bars 两格式。

⛔ 只读（mode=ro）· 0 写入 · 0 API · 0 GPU
"""
import sqlite3
import urllib.request

MD = "file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
MB = "file:/<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro"


def ro(path):
    c = sqlite3.connect(path, uri=True)
    c.execute("PRAGMA query_only=1")
    return c


def q(conn, sql, label):
    try:
        rows = conn.execute(sql).fetchall()
        print(f"  [{label}] -> {rows}")
        return rows
    except Exception as e:
        print(f"  [{label}] !! {type(e).__name__}: {e}")
        return None


print("== market_data.db :: llm_calls")
c = ro(MD)
cols = [r[1] for r in c.execute("PRAGMA table_info(llm_calls)")]
print(f"  列 = {cols}")
print(f"  总行 = {c.execute('SELECT COUNT(*) FROM llm_calls').fetchone()[0]}")
q(c, "SELECT origin, COUNT(*), SUM(task IS NULL) FROM llm_calls GROUP BY origin ORDER BY 2 DESC",
  "origin / rows / taskNULL")
q(c, "SELECT date(ts), origin, COUNT(*), SUM(task IS NULL) FROM llm_calls "
     "WHERE ts >= date('now','-14 day') GROUP BY date(ts), origin ORDER BY 1 DESC, 2", "近14日 日×origin")
q(c, "SELECT task, COUNT(*), SUM(ok=0), SUM(empty_content=1), SUM(finish_reason='length') "
     "FROM llm_calls WHERE ts >= date('now','-30 day') GROUP BY task ORDER BY 2 DESC", "近30日 task 失败面")
q(c, "SELECT COUNT(*), SUM(ok=0), SUM(empty_content=1), SUM(finish_reason='length') "
     "FROM llm_calls WHERE ts >= date('now','-7 day')", "近7日 总/失败/空/截断")

print("== minute_bars.db :: timestamp 两格式（#202 ⑨ 判据）")
m = ro(MB)
q(m, "SELECT COUNT(*), SUM(length(timestamp)=16), SUM(length(timestamp)=19) FROM minute_bars",
  "总/无秒/带秒")
q(m, "SELECT date(timestamp), SUM(length(timestamp)=16), SUM(length(timestamp)=19) "
     "FROM minute_bars WHERE date(timestamp) >= date('now','-12 day') "
     "GROUP BY date(timestamp) ORDER BY 1", "近12日 日×格式")

print("== ollama 端口（W72 前提，只读 GET）")
try:
    with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=5) as r:
        print(f"  http={r.status}")
except Exception as e:
    print(f"  http=ERR {type(e).__name__}: {str(e)[:80]}")
