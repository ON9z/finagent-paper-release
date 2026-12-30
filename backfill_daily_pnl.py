"""daily_pnl / daily_return 历史脏行回补 — 重算为「日环比」口径。

根因: _yesterday_value 锚点污染(盘中多次 take_snapshot 后锚点被当日 total 污染),
导致 daily_pnl = today - today = 0, 或锚点错位出错误非零值(如 08-06 显示 +9015 实为 +15245)。
代码修复已落地(取 date<today 最近快照 + 写快照不改锚点), 本脚本只重算历史脏行。

口径: daily_pnl[t] = total[t] - total[t-1]  (同 portfolio 连续快照)
      daily_return[t] = daily_pnl[t] / total[t-1]
      首条快照(无前值)不动; cumulative_pnl/return 本已正确(总-本金), 不动。

用法:
    python backfill_daily_pnl.py            # 备份 + 重算 + 写库 + 打印对比
    python backfill_daily_pnl.py --dry-run  # 只打印将要改的行, 不写库
"""

import sys
import sqlite3
from datetime import datetime

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main(dry_run: bool = False):
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=30000")

    # 备份必须先于任何 UPDATE, 且幂等(已存在则不重建, 保留原始数据)
    if not dry_run:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS sim_daily_snapshots_bak_20260825 AS "
            "SELECT * FROM sim_daily_snapshots")

    portfolios = conn.execute(
        "SELECT id, initial_capital FROM sim_portfolios ORDER BY id").fetchall()

    changed = 0
    for pf_id, _ in portfolios:
        rows = conn.execute(
            "SELECT date, total_value, daily_pnl, daily_return FROM sim_daily_snapshots "
            "WHERE portfolio_id=? ORDER BY date", (pf_id,)).fetchall()
        if len(rows) < 2:
            continue
        prev_total = rows[0][1]
        for i in range(1, len(rows)):
            date, total, old_pnl, old_ret = rows[i]
            new_pnl = round(total - prev_total, 2)
            new_ret = round(new_pnl / prev_total, 6) if prev_total > 0 else 0.0
            if (old_pnl is not None and round(old_pnl, 2) != new_pnl) or (old_ret is not None and round(old_ret, 6) != new_ret):
                if dry_run:
                    print(f"  [DRY] pf={pf_id} {date}: pnl {old_pnl}->{new_pnl}  ret {old_ret}->{new_ret}")
                else:
                    conn.execute(
                        "UPDATE sim_daily_snapshots SET daily_pnl=?, daily_return=? "
                        "WHERE portfolio_id=? AND date=?",
                        (new_pnl, new_ret, pf_id, date))
                changed += 1
            prev_total = total

    if dry_run:
        print(f"\n[DRY-RUN] 将修正 {changed} 行 (未写库)")
    else:
        conn.commit()
        print(f"\n已修正 {changed} 行, 备份表 sim_daily_snapshots_bak_20260825 就绪")
    conn.close()


if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv)
