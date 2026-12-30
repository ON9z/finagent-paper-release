import sqlite3

c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

print("=== 今日(08-14) 所有订单的操作原因 ===")
rows = c.execute("""
    SELECT id, portfolio_id, symbol, direction, quantity, fill_price, reason, notes, placed_at
    FROM sim_orders WHERE substr(placed_at,1,10)='2026-08-14' AND status='FILLED'
    ORDER BY placed_at
""").fetchall()
for r in rows:
    pf = "猎豹" if r[1]==1 else "鳄鱼"
    reason = r[6] or r[7] or "(无)"
    price = f"@{r[5]:.2f}" if r[5] is not None else ""
    print(f"  {str(r[8])[:19]} [{pf}] {r[2]} {r[3]} {r[4]:.0f}股 {price} | {reason[:60]}")

c.close()
