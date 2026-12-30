"""补拉全市场非僵尸股 + ETF 的 1 年日线历史。

策略:
  1. 识别需要补拉的股票(非ST/非停牌/非ETF/B股, 且无完整1年历史)
  2. 用 SinaClient 逐只拉取 1 年日线
  3. ETF 用 SinaClient 尝试(失败则跳过, ETF日线对训练价值有限)
"""

import sys, sqlite3, time
sys.path.insert(0, ".")
from datetime import date, timedelta

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
HISTORY_DAYS = 365

def identify_targets():
    """识别需要补拉的股票列表。"""
    conn = sqlite3.connect(DB)
    # 所有非ST股票 (排除 ETF 5/1/15开头, B股 9开头, 北交所 8/4开头)
    all_stocks = [r[0] for r in conn.execute(
        "SELECT code FROM stocks WHERE is_st=0 "
        "AND code NOT LIKE '5%' AND code NOT LIKE '1%' AND code NOT LIKE '9%' "
        "AND code NOT LIKE '8%' AND code NOT LIKE '4%' "
        "AND code NOT LIKE '159%' AND code NOT LIKE '510%' "
        "ORDER BY code"
    ).fetchall()]

    # 已有 1 年历史(>=200天)的股票
    has_full_history = set(r[0] for r in conn.execute(
        "SELECT code FROM stock_daily WHERE close>0 GROUP BY code HAVING COUNT(DISTINCT date) >= 200"
    ).fetchall())

    targets = [c for c in all_stocks if c not in has_full_history]
    conn.close()
    return targets, len(all_stocks), len(has_full_history)

def backfill(targets, limit=None):
    """补拉目标股票的 1 年日线。"""
    from src.data.sources.sina_client import SinaClient
    sc = SinaClient(cache_enabled=False, rate_limit_per_minute=200)

    end = date.today()
    start = end - timedelta(days=HISTORY_DAYS)
    start_str = start.strftime("%Y%m%d")
    end_str = end.strftime("%Y%m%d")

    if limit:
        targets = targets[:limit]

    print(f"补拉 {len(targets)} 只股票, {start}~{end}...")

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=10000")
    stored = 0; failed = 0; total_rows = 0

    for i, code in enumerate(targets):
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
                        total_rows += 1
                    except Exception:
                        pass
                stored += 1
            else:
                failed += 1
        except Exception:
            failed += 1
        if (i+1) % 50 == 0:
            conn.commit()
            print(f"  进度 {i+1}/{len(targets)}: 成功{stored} 失败{failed} 累计{total_rows}行")

    conn.commit(); conn.close()
    print(f"\n补拉完成: {stored} 成功, {failed} 失败, 累计 {total_rows} 行")
    return stored

if __name__ == "__main__":
    print(f"=== 全市场日线补拉 {time.strftime('%H:%M:%S')} ===\n")
    targets, total, has_full = identify_targets()
    print(f"非僵尸股总数: {total}, 已有1年历史: {has_full}, 需补拉: {len(targets)}")

    # 分批补拉(每批500只, 避免单次超时)
    BATCH = 500
    for i in range(0, len(targets), BATCH):
        batch = targets[i:i+BATCH]
        print(f"\n--- 批次 {i//BATCH + 1} ({len(batch)}只) ---")
        backfill(batch)

    # 最终统计
    conn = sqlite3.connect(DB)
    r = conn.execute("SELECT COUNT(DISTINCT date), COUNT(*) FROM stock_daily WHERE close>0").fetchone()
    full = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily WHERE close>0 GROUP BY code HAVING COUNT(DISTINCT date)>=200").fetchall()
    conn.close()
    print(f"\n=== 最终统计 ===")
    print(f"日线: {r[1]:,} 行, {r[0]} 个日期")
    print(f"有1年完整历史的股票: {len(full)} 只")
