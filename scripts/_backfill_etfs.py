"""Targeted ETF minute bar backfill for T+0 trading."""
import sys, sqlite3, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.backfill_minute import fetch_sina_minute, store_bars, init_progress

DB_PATH = Path("<EXCLUDED_DATA_ROOT>/minute_bars.db")

# Key T+0 ETFs (liquid, high volume)
PRIORITY_ETFS = [
    # Cross-border (T+0)
    "159920",  # 恒生ETF
    "513100",  # 纳指ETF
    "513050",  # 中概互联
    "159941",  # 纳指ETF
    # Gold/Commodity (T+0)
    "518880",  # 黄金ETF
    "159934",  # 黄金ETF
    # Bond (T+0)
    "511010",  # 国债ETF
    "511260",  # 十年国债
    # Major A-share ETFs
    "510050",  # 上证50
    "510300",  # 沪深300
    "510500",  # 中证500
    "159915",  # 创业板
    "588000",  # 科创50
    "512880",  # 证券ETF
    "512100",  # 1000ETF
    "159919",  # 沪深300ETF(SZ)
    "159845",  # 中证1000
    "159949",  # 创业板50
]

def main():
    conn = sqlite3.connect(str(DB_PATH))
    init_progress(conn)

    # Ensure table exists
    conn.execute("""
        CREATE TABLE IF NOT EXISTS minute_bars (
            code TEXT, timestamp TEXT, open REAL, high REAL,
            low REAL, close REAL, volume REAL, amount REAL,
            PRIMARY KEY (code, timestamp)
        )
    """)
    conn.commit()

    # Check which ETFs need data
    pending = []
    for code in PRIORITY_ETFS:
        cnt = conn.execute(
            "SELECT COUNT(*) FROM minute_bars WHERE code=?", (code,)
        ).fetchone()[0]
        if cnt < 500:
            pending.append((code, cnt))
            print(f"  NEED: {code} ({cnt} bars)")
        else:
            print(f"  OK:   {code} ({cnt} bars)")

    if not pending:
        print("\nAll ETFs have sufficient data!")
        conn.close()
        return

    print(f"\nFetching {len(pending)} ETFs...")
    t0 = time.time()
    total = 0

    for i, (code, before) in enumerate(pending):
        bars = fetch_sina_minute(code)
        if bars:
            n = store_bars(conn, code, bars)
            total += n
            print(f"  [{i+1:2d}/{len(pending)}] {code}: +{n} bars")
        else:
            print(f"  [{i+1:2d}/{len(pending)}] {code}: no data")
        time.sleep(0.5)  # Gentle rate limit

    conn.commit()
    conn.close()

    elapsed = time.time() - t0
    print(f"\nDone in {elapsed:.0f}s: {total:,} bars added")

    # Show new stats
    conn2 = sqlite3.connect(str(DB_PATH))
    for code, _ in pending:
        cnt = conn2.execute(
            "SELECT COUNT(*) FROM minute_bars WHERE code=?", (code,)
        ).fetchone()[0]
        badge = "OK" if cnt >= 500 else "LOW"
        print(f"  {badge:4s} {code}: {cnt} bars")
    conn2.close()


if __name__ == "__main__":
    main()
