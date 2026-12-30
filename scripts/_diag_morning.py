# -*- coding: utf-8 -*-
"""诊断 #31: 分钟采集上午缺失。输出 UTF-8 到文件。"""
import sqlite3
from datetime import datetime

OUT = r"C:/Users/<USER>\finagent\scripts\_diag_morning_out.txt"
L = []
def p(s=""):
    L.append(str(s))

now = datetime.now()
p(f"现在时间: {now.strftime('%Y-%m-%d %H:%M:%S')} 周{now.weekday()+1}")

conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
cur = conn.cursor()

p("\n=== 逐交易日覆盖(最近 12 个有数据的交易日) ===")
rows = cur.execute("""
    SELECT substr(timestamp,1,10) d, COUNT(*) bars, COUNT(DISTINCT code) codes,
           MIN(timestamp) mn, MAX(timestamp) mx
    FROM minute_bars
    GROUP BY d ORDER BY d DESC LIMIT 12
""").fetchall()
for d, bars, codes, mn, mx in rows:
    p(f"{d}: {bars:>8} bars  {codes:>5} codes  {mn} ~ {mx}")

p("\n=== 逐日逐小时 bar 分布(看上午 9-11 是否缺失) ===")
for d, _, _, _, _ in rows:
    hour_rows = cur.execute("""
        SELECT substr(timestamp,12,2) h, COUNT(*) n
        FROM minute_bars WHERE timestamp LIKE ? GROUP BY h ORDER BY h
    """, (d + "%",)).fetchall()
    by_hour = {h: n for h, n in hour_rows}
    line = f"{d}: "
    for h in ["09","10","11","13","14","15"]:
        line += f"{h}={by_hour.get(h,0):>6}  "
    p(line)

p("\n=== 全宇宙快照(单分钟 bar 数>5000 的时间戳, 即 collect_full_universe 落点) ===")
full = cur.execute("""
    SELECT timestamp, COUNT(*) n FROM minute_bars
    WHERE timestamp LIKE '2026-08-24%' GROUP BY timestamp HAVING n>5000 ORDER BY timestamp
""").fetchall()
p(f"08-24 全宇宙快照次数: {len(full)}")
if full:
    p(f"  首次: {full[0][0]} (n={full[0][1]})")
    p(f"  末次: {full[-1][0]} (n={full[-1][1]})")
    # 找缺口
    from datetime import datetime as dt
    ts = [dt.strptime(t, "%Y-%m-%d %H:%M") for t, _ in full]
    p("  相邻快照间隔>8分钟(停摆窗口):")
    for a, b in zip(ts, ts[1:]):
        gap = (b - a).total_seconds() / 60
        if gap > 8:
            p(f"    {a:%H:%M} -> {b:%H:%M}  ({gap:.0f} 分钟)")

p("\n=== 今天(2026-08-25) 分钟数据 ===")
today = cur.execute("""
    SELECT COUNT(*), COUNT(DISTINCT code), MIN(timestamp), MAX(timestamp)
    FROM minute_bars WHERE timestamp LIKE '2026-08-25%'
""").fetchone()
p(f"bars={today[0]} codes={today[1]} {today[2]} ~ {today[3]}")

conn.close()

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("done")
