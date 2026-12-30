import sqlite3, json, urllib.request
from datetime import date

c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
today = date.today().strftime("%Y-%m-%d")

print(f"=== 双账户交易情况检查（{today}）===\n")

# 1. 双账户总览
print("--- 账户总览 ---")
for name, pf_id in [("main_paper", 1), ("portfolio_2", 2)]:
    pf = c.execute("SELECT name, initial_capital, cash FROM sim_portfolios WHERE id=?", (pf_id,)).fetchone()
    if not pf:
        continue
    pos_val = c.execute("SELECT COALESCE(SUM(market_value),0) FROM sim_positions WHERE portfolio_id=? AND total_qty>0", (pf_id,)).fetchone()[0]
    total = pf[2] + float(pos_val or 0)
    ret = (total - pf[1]) / pf[1] * 100
    n_pos = c.execute("SELECT COUNT(*) FROM sim_positions WHERE portfolio_id=? AND total_qty>0", (pf_id,)).fetchone()[0]
    label = "猎豹" if pf_id == 1 else "鳄鱼"
    print(f"  {label}({name}): 现金={pf[2]:.0f} 持仓市值={float(pos_val or 0):.0f} 总={total:.0f} 收益={ret:+.2f}% 持仓数={n_pos}")

# 2. 今日成交
print("\n--- 今日成交 ---")
for r in c.execute("""
    SELECT portfolio_id, symbol, direction, quantity, price, amount, executed_at
    FROM sim_trades WHERE substr(executed_at,1,10)=? ORDER BY executed_at
""", (today,)).fetchall():
    pf = "猎豹" if r[0]==1 else "鳄鱼"
    print(f"  {str(r[6])[11:19]} [{pf}] {r[1]} {r[2]} {r[3]:.0f}股 @{r[4]:.2f} 金额={r[5]:.0f}")

# 3. 当前持仓明细（浮盈浮亏）
for name, pf_id, label in [("main_paper", 1, "猎豹"), ("portfolio_2", 2, "鳄鱼")]:
    print(f"\n--- {label}持仓明细 ---")
    for r in c.execute("""
        SELECT symbol, total_qty, avg_cost, current_price, unrealized_pnl, holding_days, peak_price
        FROM sim_positions WHERE portfolio_id=? AND total_qty>0 ORDER BY unrealized_pnl DESC
    """, (pf_id,)).fetchall():
        pnl_pct = (r[3]-r[2])/r[2]*100 if r[2] else 0
        print(f"  {r[0]} {r[1]:.0f}股 成本={r[2]:.2f} 现价={r[3]:.2f} 浮盈={r[4]:+.0f}({pnl_pct:+.1f}%) 持有{r[5]}天")

c.close()
