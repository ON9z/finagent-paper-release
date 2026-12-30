"""Backfill ALL non-zombie ETFs — full coverage for T+0 Hunter trading."""
import sys, sqlite3, time
from pathlib import Path


def main():
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from scripts.backfill_minute import fetch_sina_minute, store_bars, init_progress

    DB_PATH = Path("<EXCLUDED_DATA_ROOT>/minute_bars.db")

    # Get all ETFs with recent trading activity (non-zombie)
    market_db = Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")
    mc = sqlite3.connect(str(market_db))

    # Find active ETFs: have daily data in last 30 days + start with 1 or 5
    from datetime import date, timedelta
    cutoff = (date.today() - timedelta(days=30)).strftime("%Y%m%d")
    etfs = mc.execute("""
    SELECT DISTINCT s.code, s.name FROM stocks s
    JOIN stock_daily sd ON s.code = sd.code
    WHERE (s.code LIKE '1%' OR s.code LIKE '5%')
      AND sd.date >= ?
    ORDER BY s.code
""", (cutoff,)).fetchall()
    mc.close()

    print(f"Active ETFs (traded in last 30d): {len(etfs)}")
    if not etfs:
        # Fallback: all 1/5-prefix stocks
        mc = sqlite3.connect(str(market_db))
        etfs = mc.execute(
            "SELECT code, name FROM stocks WHERE code LIKE '1%' OR code LIKE '5%' ORDER BY code"
        ).fetchall()
        mc.close()
        print(f"All ETFs (fallback): {len(etfs)}")

    # Check which need data
    conn = sqlite3.connect(str(DB_PATH))
    init_progress(conn)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS minute_bars (
        code TEXT, timestamp TEXT, open REAL, high REAL,
        low REAL, close REAL, volume REAL, amount REAL,
        PRIMARY KEY (code, timestamp)
    )
""")
    conn.commit()

    pending = []
    for code, name in etfs:
        cnt = conn.execute("SELECT COUNT(*) FROM minute_bars WHERE code=?", (code,)).fetchone()[0]
        if cnt < 100:
            pending.append((code, name, cnt))

    conn.close()

    print(f"Need backfill: {len(pending)}")
    if not pending:
        print("All ETFs have data!")
        sys.exit(0)

    # Show what we're doing
    for c, n, cnt in pending[:10]:
        print(f"  {c} {n[:30]} ({cnt} bars)")
    if len(pending) > 10:
        print(f"  ... and {len(pending)-10} more")

    print(f"\nBackfilling {len(pending)} ETFs...")
    conn = sqlite3.connect(str(DB_PATH))
    t0 = time.time()
    total = 0

    for i, (code, name, before) in enumerate(pending):
        bars = fetch_sina_minute(code)
        if bars:
            n = store_bars(conn, code, bars)
            total += n
            # ★ 2026-09-21 修（同 scripts/tqsdk_ranking_pull.py 的缺陷类）：
            #   立刻提交。原实现只在 `% 20` 提交 ⇒ 写事务横跨最多 20 次
            #   `fetch_sina_minute` 网络往返 + 20 次 `time.sleep(0.4)`。
            #   注意原提交**写在 `if bars:` 里面** ⇒ 空结果时根本不提交，持锁更久。
            conn.commit()
            if (i+1) % 20 == 0 or i == len(pending)-1:
                elapsed = time.time() - t0
                rate = (i+1) / max(elapsed, 1) * 60
                eta = (len(pending) - i - 1) / max(rate, 1)
                print(f"  [{i+1:4d}/{len(pending)}] {code}: +{n} bars | total={total:,} | {rate:.0f}/min | ETA {eta:.0f}s")
        else:
            if (i+1) % 50 == 0:
                print(f"  [{i+1:4d}/{len(pending)}] {code}: no data")
        time.sleep(0.4)

    conn.commit()
    conn.close()

    elapsed = time.time() - t0
    print(f"\nDone in {elapsed/60:.0f}min: {total:,} bars added")

    # Stats
    conn2 = sqlite3.connect(str(DB_PATH))
    ok = conn2.execute("SELECT COUNT(*) FROM (SELECT code, COUNT(*) as cnt FROM minute_bars WHERE (code LIKE '1%' OR code LIKE '5%') GROUP BY code HAVING cnt >= 500)").fetchone()[0]
    total_etf = conn2.execute("SELECT COUNT(DISTINCT code) FROM minute_bars WHERE code LIKE '1%' OR code LIKE '5%'").fetchone()[0]
    conn2.close()
    print(f"ETFs with >=500 bars: {ok}/{total_etf}")


if __name__ == "__main__":
    main()
