"""一次性重采 09-04 沪市日线 (stock_daily 未复权), 修复 database-is-locked 导致的沪市缺失。

背景: 09-04 16:38 盘后采集 stock_daily commit 时撞 database is locked, 沪市(6xx)从
2314 只掉到 15 只, 深市/ETF 正常。每日采集是增量, 不会自动补, 需手动重采。

用法:
  python _refetch_sh_0904.py --limit 5     # 小批量验证格式
  python _refetch_sh_0904.py               # 全量重采沪市缺失
"""
import argparse
import sqlite3
import sys
import time

sys.path.insert(0, ".")
from src.data.sources.sina_client import SinaClient

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TARGET = "2026-09-04"


def main(limit: int | None):
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")  # 加长锁等待, 避免再撞 database is locked
    codes = [r[0] for r in conn.execute(
        "SELECT code FROM stocks WHERE code LIKE '6%' AND delist_date IS NULL ORDER BY code").fetchall()]
    existing = set(r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE date=?", (TARGET,)).fetchall())
    need = [c for c in codes if c not in existing]
    if limit:
        need = need[:limit]
    print(f"沪市 {len(codes)} 只, 已采 {len(existing)}, 需重采 {len(need)} 只", flush=True)

    client = SinaClient(cache_enabled=True)
    ok = fail = 0
    for i, code in enumerate(need):
        try:
            df = client.get_stock_daily(code, TARGET, TARGET)
            if df is None or len(df) == 0:
                fail += 1
                continue
            r = df.iloc[0]
            close = float(r.get("close", 0) or 0)
            if close <= 0:
                fail += 1
                continue
            conn.execute(
                "INSERT OR IGNORE INTO stock_daily "
                "(code,date,open,high,low,close,pre_close,volume,amount,turnover,change_pct) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (code, TARGET, float(r.get("open", 0) or 0), float(r.get("high", 0) or 0),
                 float(r.get("low", 0) or 0), close, float(r.get("pre_close", 0) or 0),
                 float(r.get("volume", 0) or 0), float(r.get("amount", 0) or 0),
                 float(r.get("turnover", 0) or 0), float(r.get("change_pct", 0) or 0)))
            ok += 1
        except Exception:
            fail += 1
        if (i + 1) % 200 == 0:
            conn.commit()
            print(f"  [{i + 1}/{len(need)}] ok={ok} fail={fail}", flush=True)
        time.sleep(0.05)
    conn.commit()
    n = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily WHERE date=?", (TARGET,)).fetchone()[0]
    n6 = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily WHERE date=? AND code LIKE '6%'",
                      (TARGET,)).fetchone()[0]
    print(f"完成: ok={ok} fail={fail}; 09-04 总 {n} 只, 沪市 {n6} 只", flush=True)
    conn.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    main(a.limit)
