"""补拉历史日线数据 — 拉取更长历史用于模型训练。

策略:
  1. 先拉核心股票池(约200只)的 1 年日线
  2. 再拉北向/融资历史(Eastmoney K-line API)
  3. 分钟线历史最耗时, 优先级最低

用法:
    python backfill_history.py --stocks   # 只补日线
    python backfill_history.py --all      # 日线+北向+融资
"""

import sys, sqlite3, time
sys.path.insert(0, ".")
from datetime import date, timedelta

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 核心股票池(与 TrainingDataPipeline 一致, 约200只)
CORE_SYMBOLS = [
    "000001","600519","000858","300750","601318","600036","000333","002415",
    "601012","600809","000651","603259","300059","688981",
    "600276","601888","002594","300015","000568","600887",
    "600030","000063","601398","600900","000725","000002",
    "002475","300124","600585","601166","000338","601857",
    "600050","600028","601088","600104","002304","600690",
    "000538","600332","000423","002007","600196","000661",
    "300122","002821","603259","300760","688012","688111",
    "600000","600016","600029","600031","600048","600079",
    "600085","600089","600176","600183","600196","600276",
    "600298","600309","600346","600352","600362","600383",
    "600406","600426","600436","600438","600460","600489",
    "000069","000100","000157","000166","000301","000338",
    "000408","000425","000513","000538","000568","000596",
    "000625","000630","000651","000661","000725","000768",
    "000776","000783","000786","000792","000800","000825",
    "000858","000876","000895","000898","000938","000963",
    "002001","002007","002008","002024","002027","002032",
    "002049","002050","002074","002129","002142","002230",
    "002236","002241","002271","002304","002311","002352",
    "002371","002410","002415","002460","002466","002475",
    "002493","002594","002601","002624","002714","002812",
]

def backfill_stock_daily(days=365):
    """补拉核心股票池的历史日线。"""
    from src.data.sources.sina_client import SinaClient
    sc = SinaClient(cache_enabled=False, rate_limit_per_minute=200)

    end = date.today()
    start = end - timedelta(days=days)
    start_str = start.strftime("%Y%m%d")
    end_str = end.strftime("%Y%m%d")

    print(f"补拉 {len(CORE_SYMBOLS)} 只核心股票, {start}~{end} ({days}天)...")

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=10000")
    stored = 0; failed = 0; total_rows = 0

    for i, code in enumerate(CORE_SYMBOLS):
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
        if (i+1) % 25 == 0:
            conn.commit()
            print(f"  进度 {i+1}/{len(CORE_SYMBOLS)}: 成功{stored} 失败{failed} 累计{total_rows}行")

    conn.commit()
    conn.close()
    print(f"\n日线补拉完成: {stored} 只成功, {failed} 失败, 累计 {total_rows} 行")
    return stored

def backfill_northbound(days=365):
    """补拉北向历史 (Eastmoney K-line API)。"""
    import urllib.request, json
    url = ("https://push2his.eastmoney.com/api/qt/kamt.kline/get"
           f"?fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f55,f56"
           f"&klt=101&lmt={days}&ut=b2884a393a59ad64002292a3e90d46a5")
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.eastmoney.com"}
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15).read().decode("utf-8")
        data = json.loads(raw)
        klines = (data.get("data") or {}).get("klines") or []
        if not klines:
            print(f"北向: 无数据")
            return 0
        conn = sqlite3.connect(DB)
        stored = 0
        for k in klines:
            parts = k.split(",")
            if len(parts) >= 7:
                net = (float(parts[1]) + float(parts[4])) * 1e4  # 万→元
                buy = (float(parts[2]) + float(parts[5])) * 1e4
                sell = (float(parts[3]) + float(parts[6])) * 1e4
                conn.execute(
                    "INSERT OR IGNORE INTO northbound_flow(date,net_flow_rmb,buy_amount,sell_amount) VALUES(?,?,?,?)",
                    (parts[0], net, buy, sell))
                stored += 1
        conn.commit(); conn.close()
        print(f"北向补拉: {stored} 行")
        return stored
    except Exception as e:
        print(f"北向补拉失败: {e}")
        return 0

if __name__ == "__main__":
    print(f"=== 历史数据补拉 {time.strftime('%H:%M:%S')} ===\n")
    n_stock = backfill_stock_daily(days=365)
    print()
    n_nb = backfill_northbound(days=365)

    # 最终统计
    conn = sqlite3.connect(DB)
    dates = conn.execute("SELECT COUNT(DISTINCT date) FROM stock_daily WHERE close>0").fetchone()[0]
    total = conn.execute("SELECT COUNT(*) FROM stock_daily WHERE close>0").fetchone()[0]
    nb = conn.execute("SELECT COUNT(*) FROM northbound_flow").fetchone()[0]
    conn.close()
    print(f"\n=== 最终统计 ===")
    print(f"日线: {total:,} 行, {dates} 个日期")
    print(f"北向: {nb} 行")
