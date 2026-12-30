"""Backfill Aug 10 daily data for all active stocks via SinaClient."""
import sys; sys.path.insert(0, '.')


def main():
    import sqlite3, time
    from src.data.sources.sina_client import SinaClient

    target = "20260810"
    db = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

    # Get active stock codes
    conn = sqlite3.connect(db)
    codes = [r[0] for r in conn.execute(
        "SELECT code FROM stocks WHERE code NOT LIKE '1%' AND code NOT LIKE '5%' "
        "AND code NOT LIKE '8%' ORDER BY code").fetchall()]
    print(f"Target: {len(codes)} stocks for {target}")

    # Check existing
    have = {r[0] for r in conn.execute("SELECT DISTINCT code FROM stock_daily WHERE date=? AND close>0",(target,)).fetchall()}
    need = [c for c in codes if c not in have]
    print(f"Have: {len(have)}, Need: {len(need)}")

    sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
    t0 = time.time(); stored = 0
    for i, sym in enumerate(need):
        try:
            df = sc.get_stock_daily(sym, target, target)
            if df is not None and len(df) > 0:
                r = df.iloc[0]; close = float(r.get('close',0))
                if close <= 0: continue
                conn.execute(
                    "INSERT INTO stock_daily(code,date,open,high,low,close,pre_close,volume,amount,change_pct,turnover) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (sym, target, float(r.get('open',0) or 0), float(r.get('high',0) or 0),
                     float(r.get('low',0) or 0), close, float(r.get('pre_close',0) or 0),
                     float(r.get('volume',0) or 0), float(r.get('amount',0) or 0),
                     float(r.get('change_pct',0) or 0), float(r.get('turnover',0) or 0)))
                stored += 1
        except: pass
        if (i+1) % 200 == 0:
            conn.commit()
            elapsed = time.time() - t0
            rate = (i+1) / max(elapsed, 0.1) * 60
            eta = (len(need) - i - 1) / max(rate, 1)
            print(f"  [{i+1}/{len(need)}] {stored} stored | {rate:.0f}/min | ETA {eta:.0f}s")

    conn.commit()
    elapsed = time.time() - t0
    final = conn.execute("SELECT COUNT(*),COUNT(DISTINCT code) FROM stock_daily WHERE date=? AND close>0",(target,)).fetchone()
    conn.close()
    print(f"\nDONE in {elapsed:.0f}s: {final[0]} rows, {final[1]} stocks for {target}")


if __name__ == "__main__":
    main()
