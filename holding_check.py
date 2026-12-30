import sqlite3
from datetime import date

c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
today = date.today()

for pn, label, cap, ts, maxp in [
    ("main_paper", "Hunter (猎豹)", 50000, 7, 5),
    ("portfolio_2", "Validator (鳄鱼)", 500000, 20, 8),
]:
    pf = c.execute(
        "SELECT id, cash, initial_capital FROM sim_portfolios WHERE name=?", (pn,)
    ).fetchone()
    if not pf:
        continue
    pid, cash, init = pf
    pos = c.execute(
        "SELECT p.symbol, s.name, p.total_qty, p.avg_cost, p.current_price, "
        "p.market_value, p.unrealized_pnl, p.holding_days "
        "FROM sim_positions p LEFT JOIN stocks s ON s.code=p.symbol "
        "WHERE p.portfolio_id=? AND p.total_qty>0 "
        "ORDER BY p.holding_days DESC",
        (pid,),
    ).fetchall()
    tv = cash + sum((p[5] or 0) for p in pos)
    print(f"\n=== {label} ===")
    print(f"Cash: {cash:,.0f} | Pos: {len(pos)}/{maxp} | TV: {tv:,.0f} | "
          f"Ret: {(tv/init-1)*100:+.1f}% | Time-stop: {ts}d")
    print(f"{'Sym':<8} {'Name':<10} {'Qty':>6} {'Cost':>8} {'Price':>8} "
          f"{'PnL%':>7} {'Days':>5}  Status")
    print("-" * 70)
    for sym, name, qty, cost, price, mval, pnl, days in pos:
        q = int(qty or 0)
        d = days or 0
        pv = pnl or 0
        pp = (pv / (cost * qty) * 100) if cost and qty else 0
        if d >= ts:
            st = "STOP"
        elif d >= ts * 0.7:
            st = "warn"
        elif pp < -3:
            st = "LOSS"
        elif pp > 8:
            st = "PROF"
        else:
            st = "hold"
        print(f"{sym:<8} {(name or '?')[:10]:<10} {q:>6} {cost:>8.2f} "
              f"{price:>8.2f} {pp:>+6.1f}% {d:>5}d  {st}")
c.close()
