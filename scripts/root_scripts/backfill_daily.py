"""补拉缺失股票日线数据(不删除任何数据)。

识别 stocks 表中有但 stock_daily 中缺失的股票，用 SinaClient 补拉近3个月日线。
"""

import sqlite3, sys
sys.path.insert(0, ".")
from datetime import date, timedelta

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

def identify_missing():
    conn = sqlite3.connect(DB)
    all_stocks = set(r[0] for r in conn.execute("SELECT code FROM stocks").fetchall())
    has_data = set(r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE close>0").fetchall())
    missing = all_stocks - has_data
    conn.close()
    return missing

def backfill(missing, limit=100):
    if not missing:
        print("无缺失股票")
        return 0
    from src.data.sources.sina_client import SinaClient
    sc = SinaClient(cache_enabled=False, rate_limit_per_minute=200)

    end = date.today()
    start = end - timedelta(days=90)
    start_str = start.strftime("%Y%m%d")
    end_str = end.strftime("%Y%m%d")

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=10000")
    stored = 0
    failed = 0

    print(f"补拉 {min(limit, len(missing))}/{len(missing)} 只缺失股票 ({start}~{end})...")

    for i, code in enumerate(sorted(missing)):
        if i >= limit:
            print(f"达到上限 {limit} 只，剩余 {len(missing)-limit} 只")
            break
        try:
            df = sc.get_stock_daily(code, start_str, end_str)
            if df is not None and len(df) > 0:
                for _, r in df.iterrows():
                    try:
                        d = str(r["date"])
                        if len(d) == 8 and d.isdigit():
                            d = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
                        conn.execute(
                            "INSERT OR IGNORE INTO stock_daily(code,date,open,high,low,close,volume,amount,change_pct) "
                            "VALUES(?,?,?,?,?,?,?,?,?)",
                            (code, d, float(r.get("open",0) or 0), float(r.get("high",0) or 0),
                             float(r.get("low",0) or 0), float(r.get("close",0) or 0),
                             float(r.get("volume",0) or 0), float(r.get("amount",0) or 0),
                             float(r.get("change_pct",0) or 0))
                        )
                    except Exception:
                        pass
                stored += 1
            else:
                failed += 1
        except Exception:
            failed += 1
        if (i+1) % 20 == 0:
            print(f"  进度 {i+1}: 成功{stored} 失败{failed}")

    conn.commit()
    conn.close()
    print(f"完成: 成功 {stored} 只, 失败 {failed} 只")
    return stored

if __name__ == "__main__":
    print("=== 补拉日线数据 ===\n")
    missing = identify_missing()
    print(f"缺失股票: {len(missing)} 只")
    backfill(missing, limit=100)

    conn = sqlite3.connect(DB)
    total = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily WHERE close>0").fetchone()[0]
    master = conn.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
    print(f"\n最终覆盖: {total}/{master} ({total/master*100:.0f}%)")
    conn.close()
