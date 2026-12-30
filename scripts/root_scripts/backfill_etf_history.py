"""一次性回补 ETF 的 08-17 及更早日线历史。

背景(2026-08-22): 08-18 前股票宇宙陈旧, 新 ETF 的 stock_daily 只有 08-18 起的数据,
导致 08-17 及更早日线缺口(08-17 仅 ~804 只 ETF, 08-18 起 ~1630 只)。
universe.py 的 sync_stock_universe 已修宇宙, 但新 ETF 的历史没回补。

⚠️ baostock 是 socket 数据源, 仅「工作日白天」可用(天黑/周末不可用, 禁并发)。
   请在周一~周五 09:00-16:00 之间运行本脚本。

用法:
    C:/Users/<USER>\\AppData\\Local\\Programs\\Python\\Python311\\python.exe backfill_etf_history.py
"""

import sqlite3

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
START = "20240101"
END = "20260817"


def main() -> None:
    conn = sqlite3.connect(DB, timeout=5)
    # ETF: 代码 1xxxxx / 5xxxxx(6位), 且日线最早日期 >= 08-18(即缺 08-17 前历史)。
    # LEFT JOIN + GROUP BY + HAVING 找出「没有日线」或「最早日线就是 08-18 起」的 ETF。
    rows = conn.execute(
        """
        SELECT s.code, MIN(d.date) AS min_date
        FROM stocks s
        LEFT JOIN stock_daily d ON d.code = s.code
        WHERE (s.code LIKE '1%' OR s.code LIKE '5%')
          AND length(s.code) = 6
        GROUP BY s.code
        HAVING min_date IS NULL OR min_date >= '2026-08-18'
        """
    ).fetchall()
    conn.close()

    codes = [r[0] for r in rows]
    print(f"待回补 ETF: {len(codes)} 只")
    if not codes:
        print("无需回补(历史已完整)")
        return

    from src.data.universe import _backfill_daily

    bars = _backfill_daily(codes, START, END)
    print(f"回补完成, 写入 {bars} 条 bar")

    # 验证: 08-17 的 ETF 覆盖应从 ~804 涨到 ~1630
    conn = sqlite3.connect(DB, timeout=5)
    n = conn.execute(
        "SELECT COUNT(DISTINCT code) FROM stock_daily WHERE date = '2026-08-17' "
        "AND (code LIKE '1%' OR code LIKE '5%') AND length(code) = 6"
    ).fetchone()[0]
    conn.close()
    print(f"验证: 2026-08-17 的 ETF 日线覆盖 = {n} 只")


if __name__ == "__main__":
    main()
