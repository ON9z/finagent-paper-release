# -*- coding: utf-8 -*-
"""#64 取数探针: 08-13/08-14 鳄鱼(portfolio_2) 成交/订单/快照 残留。只读。
列名实测: sim_trades.executed_at / sim_orders.placed_at|filled_at / sim_daily_snapshots.date
(#B4) 时间戳有 'T' 与 ' ' 两种分隔 → 一律 substr(col,1,10) 取日期。
"""
from __future__ import annotations
import sqlite3, sys
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
LO, HI = "2026-08-08", "2026-08-20"


def main():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=60)
    cur = c.cursor()

    # 账户 id → name
    print("[sim_portfolios]")
    for r in cur.execute("SELECT id,name,cash,initial_capital,is_active FROM sim_portfolios"):
        print("   ", r)

    # 1) 订单: 08-08~08-20
    print(f"\n[sim_orders] {LO}~{HI}  (空=无残留)")
    rows = cur.execute(
        "SELECT id,portfolio_id,symbol,direction,quantity,status,placed_at,filled_at,fill_price,filled_qty,reason "
        f"FROM sim_orders WHERE substr(placed_at,1,10) BETWEEN '{LO}' AND '{HI}' "
        f"   OR substr(filled_at,1,10) BETWEEN '{LO}' AND '{HI}' ORDER BY placed_at").fetchall()
    print(f"   行数={len(rows)}")
    for r in rows:
        print("   ", r)
    # 全表日期分布(定位 08-14 附近)
    print("   全表按 substr(placed_at,1,10) 分布 (近 20 日):")
    for r in cur.execute(
            "SELECT substr(placed_at,1,10) d, portfolio_id, COUNT(*) FROM sim_orders "
            f"WHERE substr(placed_at,1,10) BETWEEN '{LO}' AND '{HI}' GROUP BY d,portfolio_id ORDER BY d"):
        print("     ", r)

    # 2) 成交
    print(f"\n[sim_trades] {LO}~{HI}")
    rows = cur.execute(
        "SELECT id,portfolio_id,symbol,direction,quantity,price,amount,total_cost,executed_at "
        f"FROM sim_trades WHERE substr(executed_at,1,10) BETWEEN '{LO}' AND '{HI}' ORDER BY executed_at").fetchall()
    print(f"   行数={len(rows)}")
    tot_in, tot_out = 0.0, 0.0
    for r in rows:
        print("   ", r)
        if r[3] == "SELL":
            tot_in += float(r[6] or 0)
        elif r[3] == "BUY":
            tot_out += float(r[6] or 0)
    print(f"   BY 金额合计={tot_out:,.2f}  SELL 金额合计={tot_in:,.2f}  净={tot_in - tot_out:,.2f}")
    print("   全表按日期分布:")
    for r in cur.execute(
            "SELECT substr(executed_at,1,10) d, portfolio_id, direction, COUNT(*), ROUND(SUM(amount),2) FROM sim_trades "
            f"WHERE substr(executed_at,1,10) BETWEEN '{LO}' AND '{HI}' GROUP BY d,portfolio_id,direction ORDER BY d"):
        print("     ", r)

    # 3) 快照(现金/持仓市值) —— 关键: 拆分 cash 变动 = 卖出回款 + 买入支出 + 现金分红
    print(f"\n[sim_daily_snapshots] {LO}~{HI}")
    for r in cur.execute(
            "SELECT date,portfolio_id,total_value,cash,positions_value,daily_pnl,num_positions,num_trades_today "
            f"FROM sim_daily_snapshots WHERE date BETWEEN '{LO}' AND '{HI}' ORDER BY portfolio_id,date"):
        print("   ", r)

    # 3b) 备份快照: 同区间是否不同(08-25 备份)
    print(f"\n[sim_daily_snapshots_bak_20260825] {LO}~{HI}  (与主表比对)")
    for r in cur.execute(
            "SELECT date,portfolio_id,total_value,cash,positions_value FROM sim_daily_snapshots_bak_20260825 "
            f"WHERE date BETWEEN '{LO}' AND '{HI}' ORDER BY portfolio_id,date"):
        print("   ", r)

    # 4) 当前持仓(时间点快照, 无历史)
    print("\n[sim_positions] 当前态")
    for r in cur.execute(
            "SELECT portfolio_id,symbol,total_qty,available_qty,avg_cost,current_price,market_value "
            "FROM sim_positions WHERE total_qty<>0 ORDER BY portfolio_id,symbol"):
        print("   ", r)

    c.close()


if __name__ == "__main__":
    main()
