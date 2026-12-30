import sqlite3
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

print("=" * 70)
print("sim_orders 表结构")
print("=" * 70)
cols = [r[1] for r in c.execute("PRAGMA table_info(sim_orders)").fetchall()]
print(" ", cols)

print("\n" + "=" * 70)
print("sim_trades 表结构")
print("=" * 70)
cols = [r[1] for r in c.execute("PRAGMA table_info(sim_trades)").fetchall()]
print(" ", cols)

# 猎豹 = portfolio_id=1
print("\n" + "=" * 70)
print("猎豹(main_paper) 持仓盈亏明细")
print("=" * 70)
for r in c.execute("""
    SELECT symbol, total_qty, avg_cost, current_price, market_value,
           unrealized_pnl, realized_pnl, holding_days
    FROM sim_positions WHERE portfolio_id=1 AND total_qty>0
    ORDER BY unrealized_pnl
""").fetchall():
    print(f"  {r[0]} qty={r[1]} 成本={r[2]:.2f} 现价={r[3]} 市值={r[4]:.0f} "
          f"浮盈亏={r[5]:+.0f} 已实现={r[6]:+.0f} 持有{r[7]}天")

print("\n" + "=" * 70)
print("猎豹 已平仓持仓的已实现盈亏(realized_pnl != 0)")
print("=" * 70)
for r in c.execute("""
    SELECT symbol, total_qty, avg_cost, realized_pnl
    FROM sim_positions WHERE portfolio_id=1 AND (realized_pnl != 0 OR total_qty=0)
    ORDER BY realized_pnl
""").fetchall():
    print(f"  {r[0]} qty={r[1]} 成本={r[2]:.2f} 已实现盈亏={r[3]:+.0f}")

c.close()
