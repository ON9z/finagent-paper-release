# -*- coding: utf-8 -*-
"""#64 全序列现金对账: 逐日 cash_change  vs  当日成交净现金流。
若某日出现无法被成交解释的正跳变(≈19,832.67), 即为污染点。
只读。金额用 total_cost(BUY=流出, SELL=流入)。
"""
from __future__ import annotations
import sqlite3, sys
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PHANTOM = 19832.67


def main():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=60)
    cur = c.cursor()

    snaps = {}
    for d, pid, cash, pos, tot, pnl in cur.execute(
            "SELECT date,portfolio_id,cash,positions_value,total_value,daily_pnl "
            "FROM sim_daily_snapshots ORDER BY portfolio_id,date"):
        snaps.setdefault(pid, []).append((d, cash, pos, tot, pnl))

    trades = {}
    for d, pid, direction, n, cost in cur.execute(
            "SELECT substr(executed_at,1,10) d, portfolio_id, direction, COUNT(*), "
            "       ROUND(SUM(total_cost),2) "
            "FROM sim_trades GROUP BY d, portfolio_id, direction"):
        trades.setdefault((pid, d), {})[direction] = (n, cost)

    print("=" * 96)
    print("逐日对账: Δcash(快照) vs 成交净现金流(BUY 流出 / SELL 流入)")
    print("=" * 96)
    for pid, rows in sorted(snaps.items()):
        print(f"\n── portfolio_id={pid} ──")
        print(f"{'日期':<12}{'cash':>14}{'Δcash':>13}{'净成交流':>13}{'残差':>13}  标记")
        prev = None
        for d, cash, pos, tot, pnl in rows:
            net = None
            t = trades.get((pid, d))
            if t:
                buy = t.get("BUY", (0, 0.0))[1] or 0.0
                sell = t.get("SELL", (0, 0.0))[1] or 0.0
                net = round(sell - buy, 2)
            dc = None if prev is None else round(cash - prev, 2)
            resid = None if (dc is None or net is None) else round(dc - net, 2)
            mark = ""
            if resid is not None:
                if abs(resid) > 500 and abs(abs(resid) - PHANTOM) < 500:
                    mark = "  🚨 疑似18,832/19,832级"
                elif abs(resid) > 500:
                    mark = "  ⚠ 有残差(可能分红/费用/未记录)"
                else:
                    mark = "  ✓"
            print(f"{d:<12}{cash:>14,.2f}"
                  f"{(f'{dc:+,.2f}' if dc is not None else '-'):>13}"
                  f"{(f'{net:+,.2f}' if net is not None else '无成交'):>13}"
                  f"{(f'{resid:+,.2f}' if resid is not None else '-'):>13}{mark}")
            prev = cash
    c.close()


if __name__ == "__main__":
    main()
