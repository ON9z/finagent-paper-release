"""valuation_baostock_hist 近期缺口补齐 (一次性/可复用)。

背景: valuation_baostock_hist 是 10 年全宇宙回补(backfill_valuation_universe.py, 2016→今),
无每日追加器(value 因子已证伪, 活估值走 valuation_daily / valuation_baostock_daily)。
故每次回补后它会自然滞后于今天。本脚本只补「近期窗口」, 不重拉 10 年整窗。

用法:
    python backfill_valuation_hist_recent.py --start 2026-08-28 --end 2026-09-08
"""
import argparse
import sqlite3
import sys
import time
from datetime import datetime

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def get_symbols(conn) -> list[str]:
    """补齐对象 = 已在 valuation_baostock_hist 里的去重 symbol(已完成 10 年回补的宇宙)。"""
    return [r[0] for r in conn.execute(
        "SELECT DISTINCT symbol FROM valuation_baostock_hist ORDER BY symbol")]


def run(start: str, end: str, sleep_s: float = 0.15):
    from src.data.sources.baostock_client import get_valuation_history

    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=30000")
    symbols = get_symbols(conn)
    print(f"补齐 {len(symbols)} 只 valuation_baostock_hist 近期窗口 {start}~{end} "
          f"@ {datetime.now():%H:%M:%S}", flush=True)

    stored = skipped = failed = 0
    t0 = time.time()
    for i, sym in enumerate(symbols):
        # 已有 end 当日(或更晚)数据则跳过(可续)
        has_end = conn.execute(
            "SELECT 1 FROM valuation_baostock_hist WHERE symbol=? AND date>=?",
            (sym, end)).fetchone()
        if has_end:
            skipped += 1
        else:
            try:
                df = get_valuation_history(sym, start, end)
                if df is None or len(df) == 0:
                    failed += 1
                else:
                    rows = []
                    for _, r in df.iterrows():
                        d = str(r["date"])
                        if len(d) != 8:
                            continue
                        iso = f"{d[:4]}-{d[4:6]}-{d[6:]}"
                        rows.append((sym, iso, r["close"], r["pe_ttm"], r["pb"],
                                     r["ps_ttm"], r["pcf_ncf"], int(r["is_st"])))
                    conn.executemany(
                        """INSERT OR REPLACE INTO valuation_baostock_hist
                           (symbol, date, close, pe_ttm, pb, ps_ttm, pcf_ncf, is_st)
                           VALUES (?,?,?,?,?,?,?,?)""", rows)
                    stored += len(rows)
                    conn.commit()
            except Exception as e:
                conn.rollback()
                failed += 1
                if failed <= 10:
                    print(f"  {sym}: {str(e)[:60]}", flush=True)

        if (i + 1) % 200 == 0:
            el = time.time() - t0
            rate = el / (i + 1)
            eta = rate * (len(symbols) - i - 1)
            print(f"  [{i+1}/{len(symbols)}] 累计 {stored} 行 / 跳过 {skipped} / 失败 {failed} "
                  f"| 单只 {rate:.1f}s ETA {eta/60:.0f}min @ {datetime.now():%H:%M:%S}", flush=True)
        time.sleep(sleep_s)

    conn.commit()
    conn.close()
    el = time.time() - t0
    print(f"\n完成: {stored} 行 / 跳过 {skipped} / 失败 {failed} (共 {len(symbols)} 只, "
          f"耗时 {el/60:.0f}min)", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--start", type=str, default="2026-08-28")
    p.add_argument("--end", type=str, default="")
    args = p.parse_args()
    run(args.start, args.end or datetime.now().strftime("%Y-%m-%d"))
