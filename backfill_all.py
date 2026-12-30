"""Backfill daily K-line for ALL active stocks + ETFs, all dates Aug 3-11."""
import sys; sys.path.insert(0, '.')


def main():
    import sqlite3, time
    from datetime import date, timedelta
    from src.data.sources.sina_client import SinaClient

    db = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
    conn = sqlite3.connect(db)

    # Get all active codes (exclude BJ 8xxxxx/4xxxxx/9xxxxx)
    all_codes = [r[0] for r in conn.execute(
        "SELECT code FROM stocks WHERE code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%' "
        "ORDER BY code").fetchall()]
    print(f"Target: {len(all_codes)} stocks+ETFs")

    # Dates: Aug 3 to Aug 11
    dates = [(date(2026,8,3)+timedelta(days=i)).strftime("%Y%m%d") for i in range(9)]
    print(f"Dates: {dates[0]} to {dates[-1]}")

    # Check existing per date
    for d in dates:
        have = conn.execute("SELECT COUNT(*) FROM stock_daily WHERE date=? AND close>0", (d,)).fetchone()[0]
        print(f"  {d}: have {have}, need ~{len(all_codes)-have}")

    sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
    total_stored = 0
    for d in dates:
        existing = {r[0] for r in conn.execute("SELECT DISTINCT code FROM stock_daily WHERE date=? AND close>0", (d,)).fetchall()}
        need = [c for c in all_codes if c not in existing]
        if not need:
            print(f"{d}: already complete, skip")
            continue
        print(f"{d}: fetching {len(need)} codes...")
        stored = 0; t0 = time.time()
        for i, sym in enumerate(need):
            try:
                df = sc.get_stock_daily(sym, d, d)
                if df is not None and len(df) > 0:
                    r = df.iloc[0]; close = float(r.get('close',0))
                    if close > 0:
                        conn.execute(
                            "INSERT INTO stock_daily(code,date,open,high,low,close,pre_close,volume,amount,change_pct,turnover) "
                            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                            (sym, d, float(r.get('open',0) or 0), float(r.get('high',0) or 0),
                             float(r.get('low',0) or 0), close, float(r.get('pre_close',0) or 0),
                             float(r.get('volume',0) or 0), float(r.get('amount',0) or 0),
                             float(r.get('change_pct',0) or 0), float(r.get('turnover',0) or 0)))
                        stored += 1
            except: pass
            if (i+1) % 300 == 0:
                conn.commit()
                e = time.time()-t0; rate = (i+1)/max(e,0.1)*60
                print(f"  [{i+1}/{len(need)}] {stored} stored | {rate:.0f}/min | ETA {len(need)-i-1}/{rate:.0f}s")
        conn.commit()
        total_stored += stored
        print(f"  {d}: {stored} new, total {conn.execute('SELECT COUNT(*) FROM stock_daily WHERE date=? AND close>0',(d,)).fetchone()[0]}")

    conn.close()
    print(f"\nDONE: {total_stored} total new rows across {len(dates)} dates")


if __name__ == "__main__":
    main()
