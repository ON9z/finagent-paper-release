"""北向资金整体回补 2014 → 今 (akshare stock_hsgt_hist_em)。

北向资金 = 沪股通 + 深股通 净流入。2014-11 沪港通开通, 2016-12 深港通开通。
表 northbound_flow 目前 0 行(从未采集), 现补历史全量(1 次 API 调用, 含 3 页进度条)。

注意: 交易所 2024-08 起停止披露实时北向净买额, 但历史日度汇总(至 2024-08) +
累计持仓仍由 akshare 聚合可得。北向资金是市场情绪/增量资金 regime 信号(非截面 alpha)。

用法: python backfill_northbound.py
"""
import sys
import sqlite3
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

COL_MAP = {
    "日期": "date",
    "当日成交净买额": "net_flow_rmb",
    "买入成交额": "buy_amount",
    "卖出成交额": "sell_amount",
    "历史累计净买额": "cumulative",
    "当日余额": "quota_balance",
}


def init_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS northbound_flow (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT, net_flow_rmb REAL, buy_amount REAL, sell_amount REAL,
            cumulative REAL, quota_balance REAL, sh_net REAL, sz_net REAL,
            created_at TEXT
        )
    """)
    try:
        conn.execute("CREATE INDEX IF NOT EXISTS idx_nbf_date ON northbound_flow(date)")
        conn.commit()
    except sqlite3.OperationalError:
        pass  # 独占锁被 ps/pcf 回补持有, 索引非必需, 跳过


def _f(v):
    try:
        v = float(v)
        return None if v != v else v
    except (TypeError, ValueError):
        return None


def main():
    import akshare as ak
    conn = sqlite3.connect(DB, timeout=30)
    # ps/pcf 回补每 50 只(约 200s)才 commit 一次释放写锁, 必须 > 该窗口才能等到
    conn.execute("PRAGMA busy_timeout=300000")
    init_table(conn)

    frames = []
    for sym, col in (("沪股通", "sh_net"), ("深股通", "sz_net"), ("北向资金", "net_flow_rmb")):
        try:
            df = ak.stock_hsgt_hist_em(symbol=sym)
            df = df.rename(columns=COL_MAP)
            df = df[["date", "net_flow_rmb", "buy_amount", "sell_amount", "cumulative", "quota_balance"]]
            if sym != "北向资金":
                # 沪/深股通: 把净买额存进对应列(北向=沪+深)
                df = df.rename(columns={"net_flow_rmb": col})
                df = df[["date", col]]
                frames.append((df, col))
            else:
                frames.append((df, None))
            print(f"  {sym}: {len(df)} 行", flush=True)
        except Exception as e:
            print(f"  {sym} 失败: {str(e)[:80]}", flush=True)
        time.sleep(1.0)

    # 合并: 以沪股通日期为主键, 北向净买额 + 沪/深净买额
    main_df = frames[2][0] if len(frames) > 2 else None
    if main_df is None:
        print("北向资金主表拉取失败, 退出", flush=True)
        conn.close()
        return
    for df, col in frames[:2]:
        main_df = main_df.merge(df, on="date", how="left")
    main_df = main_df.rename(columns={"net_flow_rmb_x": "net_flow_rmb"}) if "net_flow_rmb_x" in main_df else main_df

    total = 0
    for _, r in main_df.iterrows():
        d = str(r.get("date", ""))[:10]
        if not d or len(d) < 10:
            continue
        conn.execute(
            """INSERT OR REPLACE INTO northbound_flow
               (date, net_flow_rmb, buy_amount, sell_amount, cumulative, quota_balance, sh_net, sz_net, created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (d, _f(r.get("net_flow_rmb")), _f(r.get("buy_amount")), _f(r.get("sell_amount")),
             _f(r.get("cumulative")), _f(r.get("quota_balance")),
             _f(r.get("sh_net")), _f(r.get("sz_net")), time.strftime("%Y-%m-%dT%H:%M:%S")))
        total += 1
    conn.commit()
    conn.close()
    print(f"完成: {total} 行 北向资金", flush=True)


if __name__ == "__main__":
    main()
