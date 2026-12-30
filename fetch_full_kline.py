"""Fetch daily K-line for ALL stocks — fast batch mode."""
from src.data.sources.sina_client import SinaClient
from src.utils.config_loader import get_data_dir
import sqlite3, time, sys


def main():

    sc = SinaClient(cache_enabled=False, rate_limit_per_minute=600)
    db_path = str(get_data_dir() / "database" / "market_data.db")
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # Count how many need data
    cur.execute("SELECT code FROM stocks ORDER BY code")
    all_codes = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT DISTINCT code FROM stock_daily WHERE date >= '20260803' AND close > 0")
    have_data = set(r[0] for r in cur.fetchall())

    needed = [c for c in all_codes if c not in have_data]
    print(f'Total: {len(all_codes)} | Have: {len(have_data)} | Need: {len(needed)}')

    total = 0
    batch = 0
    t0 = time.time()

    for i, sym in enumerate(needed):
        try:
            df = sc.get_stock_daily(sym, '20260801', '20260810')
            if df is None or len(df) == 0:
                continue
            for _, row in df.iterrows():
                d = str(row.get('date', '')).replace('-', '').strip()
                if len(d) != 8 or d < '20260801':
                    continue
                close_val = float(row.get('close', 0))
                if close_val <= 0:
                    continue
                cur.execute('SELECT id FROM stock_daily WHERE code=? AND date=?', (sym, d))
                if cur.fetchone() is None:
                    cur.execute(
                        'INSERT INTO stock_daily(code,date,open,high,low,close,volume,amount,change_pct,turnover) VALUES(?,?,?,?,?,?,?,?,?,?)',
                        (sym, d, float(row.get('open',0) or 0), float(row.get('high',0) or 0),
                         float(row.get('low',0) or 0), close_val, float(row.get('volume',0) or 0),
                         float(row.get('amount',0) or 0), float(row.get('change_pct',0) or 0),
                         float(row.get('turnover',0) or 0)))
                    total += 1
        except Exception:
            continue

        if (i+1) % 200 == 0:
            conn.commit()
            elapsed = time.time() - t0
            rate = (i+1) / max(elapsed, 0.1) * 60
            eta = (len(needed) - i - 1) / max(rate, 1)
            print(f'  [{i+1}/{len(needed)}] {total} rows | {rate:.0f}/min | ETA {eta:.0f}s')

    conn.commit()
    elapsed = time.time() - t0
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT code) FROM stock_daily WHERE date >= '20260803' AND close > 0")
    t, syms = cur.fetchone()
    print(f'\nDONE in {elapsed:.0f}s: {t} rows, {syms} stocks since Aug 3')
    conn.close()


if __name__ == "__main__":
    main()
