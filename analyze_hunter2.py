import sqlite3
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

print("=" * 70)
print("猎豹(main_paper) 全部成交记录 (sim_trades)")
print("=" * 70)
rows = c.execute("""
    SELECT symbol, direction, quantity, price, amount, commission, stamp_tax, total_cost, executed_at
    FROM sim_trades WHERE portfolio_id=1
    ORDER BY executed_at
""").fetchall()
print(f"共 {len(rows)} 笔")
for r in rows:
    print(f"  {r[8]} {r[0]} {r[1]} {r[2]}股 @{r[3]:.2f} 金额={r[4]:.0f} 佣金={r[5]:.1f} 印花={r[6]:.1f} 总成本={r[7]:.0f}")

# 汇总：买入总额 vs 卖出总额
print("\n" + "=" * 70)
print("猎豹 买入/卖出汇总")
print("=" * 70)
for r in c.execute("""
    SELECT direction, SUM(amount) as total_amt, SUM(commission) as total_comm,
           SUM(stamp_tax) as total_stamp, COUNT(*)
    FROM sim_trades WHERE portfolio_id=1
    GROUP BY direction
""").fetchall():
    print(f"  {r[0]}: 金额={r[1]:.0f} 佣金={r[2]:.1f} 印花={r[3]:.1f} 笔数={r[4]}")

# 按股票分组算净盈亏（简化：卖出金额 - 买入金额 - 费用）
print("\n" + "=" * 70)
print("猎豹 按股票净盈亏（卖出-买入）")
print("=" * 70)
for r in c.execute("""
    SELECT symbol,
           SUM(CASE WHEN direction='BUY' THEN -amount ELSE 0 END) as buy_amt,
           SUM(CASE WHEN direction='SELL' THEN amount ELSE 0 END) as sell_amt,
           SUM(amount) as net_amt,
           SUM(total_cost) as net_cost
    FROM sim_trades WHERE portfolio_id=1
    GROUP BY symbol ORDER BY net_amt
""").fetchall():
    print(f"  {r[0]}: 买入={r[1]:.0f} 卖出={r[2]:.0f} 净额={r[3]:+.0f} 净成本={r[4]:+.0f}")

# 总费用
print("\n" + "=" * 70)
print("猎豹 总费用")
print("=" * 70)
r = c.execute("""
    SELECT SUM(commission), SUM(stamp_tax), SUM(transfer_fee), SUM(total_cost), SUM(amount)
    FROM sim_trades WHERE portfolio_id=1
""").fetchone()
print(f"  佣金={r[0]:.1f} 印花税={r[1]:.1f} 过户费={r[2]:.1f} 总成本={r[3]:.0f} 总金额={r[4]:.0f}")

# 订单状态分布
print("\n" + "=" * 70)
print("猎豹 订单状态分布 (sim_orders)")
print("=" * 70)
for r in c.execute("""
    SELECT status, COUNT(*) FROM sim_orders WHERE portfolio_id=1 GROUP BY status
""").fetchall():
    print(f"  {r[0]}: {r[1]}")

c.close()
