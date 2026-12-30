# -*- coding: utf-8 -*-
"""探针: 确认 stock_daily / minute_bars / money_flow_daily 字段与历史深度,
用于连板高度/筹码乖离率/大盘风控阀的可行性验证。结果写 UTF-8 文件避免 GBK 乱码。"""
import sqlite3

MD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
MB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
OUT = r"C:/Users/<USER>\finagent\scripts\_probe_limitup_out.txt"

lines = []

def p(s=""):
    lines.append(str(s))

def table_info(conn, table):
    try:
        cols = conn.execute(f"PRAGMA table_info({table})").fetchall()
        p(f"--- {table} columns ---")
        for c in cols:
            p(f"  {c[1]} {c[2]}")
    except Exception as e:
        p(f"--- {table} ERROR: {e}")

c = sqlite3.connect(MD)
p("=== market_data.db tables ===")
tabs = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
p(", ".join(tabs))
table_info(c, "stock_daily")
table_info(c, "money_flow_daily")
table_info(c, "dragon_tiger")

# stock_daily history depth + sample
p("\n=== stock_daily depth ===")
r = c.execute("SELECT MIN(date), MAX(date), COUNT(*), COUNT(DISTINCT code) FROM stock_daily WHERE close>0").fetchone()
p(f"date range: {r[0]} ~ {r[1]}, rows={r[2]}, distinct codes={r[3]}")

# sample a limit-up-ish day: find codes with change_pct >= 9.8 on a recent day
p("\n=== sample high-change days (recent) ===")
rows = c.execute(
    "SELECT date, COUNT(*) FROM stock_daily WHERE close>0 AND change_pct>=9.8 GROUP BY date ORDER BY date DESC LIMIT 5"
).fetchall()
for d, n in rows:
    p(f"  {d}: {n} stocks with chg>=9.8%")

# pre_close availability
p("\n=== pre_close / amount / turnover availability ===")
r = c.execute("SELECT COUNT(*), SUM(pre_close IS NOT NULL), SUM(pre_close>0), SUM(amount>0), SUM(turnover>0) FROM stock_daily WHERE close>0").fetchone()
p(f"rows={r[0]}, pre_close notnull={r[1]}, pre_close>0={r[2]}, amount>0={r[3]}, turnover>0={r[4]}")

# money_flow_daily depth
p("\n=== money_flow_daily depth ===")
r = c.execute("SELECT MIN(date), MAX(date), COUNT(*), COUNT(DISTINCT symbol) FROM money_flow_daily").fetchone()
p(f"date range: {r[0]} ~ {r[1]}, rows={r[2]}, distinct symbols={r[3]}")
# medium/small populated since when
r = c.execute("SELECT date, COUNT(*), SUM(medium!=0), SUM(small!=0) FROM money_flow_daily GROUP BY date ORDER BY date DESC LIMIT 8").fetchall()
p("  recent money_flow_daily rows (date, total, medium!=0, small!=0):")
for d, t, m, s in r:
    p(f"    {d}: total={t} medium_nz={m} small_nz={s}")

# 全市场主力净流入额 sample: SUM(main_net/100 * amount)
p("\n=== 全市场主力净流入额(元) by date (main_net% x amount) ===")
rows = c.execute("""
    SELECT mf.date, ROUND(SUM(mf.main_net/100.0 * sd.amount),0) AS main_yuan, COUNT(*)
    FROM money_flow_daily mf JOIN stock_daily sd ON mf.symbol=sd.code AND mf.date=sd.date
    WHERE sd.amount>0 GROUP BY mf.date ORDER BY mf.date DESC LIMIT 10
""").fetchall()
for d, m, n in rows:
    p(f"  {d}: 主力净流入≈{m:,.0f} 元, n={n}")
c.close()

# minute_bars depth
mb = sqlite3.connect(MB)
p("\n=== minute_bars.db tables ===")
tabs = [r[0] for r in mb.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
p(", ".join(tabs))
table_info(mb, "minute_bars")
r = mb.execute("SELECT MIN(timestamp), MAX(timestamp), COUNT(*), COUNT(DISTINCT code) FROM minute_bars").fetchone()
p(f"minute_bars: ts range {r[0]} ~ {r[1]}, rows={r[2]}, codes={r[3]}")
mb.close()

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("done")
