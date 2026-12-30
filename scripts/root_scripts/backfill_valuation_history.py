"""估值历史回补 — baostock 日线估值补拉 Tencent 漏采的历史交易日(如 08-20/08-21)。

Tencent 估值(qt.gtimg.cn)是实时接口只能采当天; 若当天采集崩溃/漏跑(如 08-20
ImportError), 该日估值永久缺失, 无法"次日自然补拉"。baostock get_valuation_history
能取历史 peTTM/pbMRQ/close, 回填 valuation_daily 的 pe_ttm/pb/price。
(市值/换手/涨跌停字段 baostock 无, 留 NULL — 已注明是第二来源。)

用法:
    python backfill_valuation_history.py --dates 2026-08-20,2026-08-21
    python backfill_valuation_history.py --dates 2026-08-20,2026-08-21 --dry-run
"""

import sys
import sqlite3
import time
from datetime import date, timedelta

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def get_target_symbols() -> list[str]:
    """采集目标: 持仓 + 活跃池(成交额 Top50), 与 collect_valuation.py 一致。"""
    conn = sqlite3.connect(DB, timeout=30)
    symbols = set()
    for r in conn.execute("SELECT DISTINCT symbol FROM sim_positions WHERE total_qty>0"):
        symbols.add(r[0])
    for r in conn.execute(
        "SELECT code FROM stock_daily WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
        "AND close>0 AND amount>10000000 AND code NOT LIKE '5%' AND code NOT LIKE '1%' "
        "ORDER BY amount DESC LIMIT 50"):
        symbols.add(r[0])
    conn.close()
    return sorted(symbols)


def backfill(dates: list[str], dry_run: bool = False) -> int:
    from src.data.sources.baostock_client import get_valuation_history

    # 拉取窗口: 目标日期前后各 2 天, 保证 baostock 返回覆盖目标日
    d0 = min(dates)
    d1 = max(dates)
    start = (date.fromisoformat(d0) - timedelta(days=2)).strftime("%Y-%m-%d")
    end = (date.fromisoformat(d1) + timedelta(days=2)).strftime("%Y-%m-%d")

    want = {d.replace("-", "") for d in dates}  # 目标日期 → YYYYMMDD
    symbols = get_target_symbols()
    print(f"回补 {len(symbols)} 只, 目标日期 {dates}, baostock 窗口 {start}~{end}")

    conn = sqlite3.connect(DB, timeout=30)
    stored = failed = 0
    for i, sym in enumerate(symbols):
        try:
            df = get_valuation_history(sym, start, end)
            if df is None or len(df) == 0:
                failed += 1
                continue
            hit = 0
            for _, r in df.iterrows():
                d = str(r["date"])
                if d not in want:
                    continue
                iso = f"{d[:4]}-{d[4:6]}-{d[6:]}"
                if dry_run:
                    hit += 1
                    continue
                # 只填 baostock 有的字段; 市值/换手/涨跌停留 NULL
                conn.execute(
                    """INSERT OR IGNORE INTO valuation_daily
                       (symbol, date, price, pe_ttm, pb,
                        mcap_yi, float_mcap_yi, turnover_pct, limit_up, limit_down)
                       VALUES (?,?,?,?,?,NULL,NULL,NULL,NULL,NULL)""",
                    (sym, iso, r["close"], r["pe_ttm"], r["pb"]))
                hit += 1
            stored += hit
        except Exception as e:
            print(f"  {sym}: 失败 {e}")
            failed += 1
        if (i + 1) % 20 == 0:
            print(f"  [{i+1}/{len(symbols)}] 累计回补 {stored} 行")
        time.sleep(0.15)  # baostock 串行 + 间隔

    conn.commit()
    conn.close()
    print(f"\n完成: {stored} 行{' (dry-run 未写库)' if dry_run else ''}, {failed} 只失败")
    return stored


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="baostock 回补 valuation_daily 历史缺口")
    p.add_argument("--dates", type=str, default="2026-08-20,2026-08-21")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    dates = [d.strip() for d in args.dates.split(",") if d.strip()]
    backfill(dates, dry_run=args.dry_run)
