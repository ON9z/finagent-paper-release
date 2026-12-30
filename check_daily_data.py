import sqlite3
from datetime import date

c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
today = "2026-08-14"

print(f"=== 今日({today})数据拉取状态 ===\n")

# 各数据表今日状态
checks = [
    ("stock_daily 日线", "stock_daily", "date"),
    ("index_daily 指数", "index_daily", "date"),
    ("money_flow_daily 资金流", "money_flow_daily", "date"),
    ("dragon_tiger 龙虎榜", "dragon_tiger", "date"),
    ("block_trades 大宗交易", "block_trades", "date"),
    ("margin_trading 融资融券", "margin_trading", "date"),
    ("valuation_daily 估值", "valuation_daily", "date"),
    ("daily_briefings 简报", "daily_briefings", "date"),
    ("policy_events 政策", "policy_events", "publish_date"),
    ("news_articles 新闻", "news_articles", "publish_time"),
]

for label, tbl, col in checks:
    try:
        latest = c.execute(f"SELECT MAX({col}) FROM {tbl}").fetchone()[0]
        today_cnt = c.execute(f"SELECT COUNT(*) FROM {tbl} WHERE {col} LIKE ?", (today + "%",)).fetchone()[0]
        status = "✅" if today_cnt > 0 else "❌"
        print(f"  {status} {label:24s} 最新={str(latest)[:19]:20s} 今日行数={today_cnt}")
    except Exception as e:
        print(f"  ❌ {label:24s} ERR: {e}")

# T+3 挂单
print("\n--- T+3 波段挂单 ---")
for r in c.execute("SELECT id, symbol, quantity, limit_price, order_type, status FROM pending_orders WHERE order_type='t3_band' ORDER BY id DESC LIMIT 5").fetchall():
    print(f"  订单{r[0]}: {r[1]} {r[2]}股 @{r[3]} 类型={r[4]} 状态={r[5]}")

# 简报类型
print("\n--- 今日简报 ---")
for r in c.execute("SELECT type, title FROM daily_briefings WHERE date=? ORDER BY type", (today,)).fetchall():
    print(f"  {r[0]}: {(r[1] or '')[:40]}")

c.close()

# 分钟线
m = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
r = m.execute("SELECT MAX(timestamp), COUNT(*) FROM minute_bars WHERE timestamp LIKE ?", (today + "%",)).fetchone()
print(f"\n--- 分钟线 ---")
print(f"  minute_bars 今日: {r[1]} 行, 最新 {r[0]}")
m.close()
