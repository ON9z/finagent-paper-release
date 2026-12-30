"""涨停股 5 分钟线回补(2026-08-29): 为「封板时间」因子补历史分钟数据, baostock 源。

背景: 东财 push2his K线接口对单 IP 反爬限流(连沪市码也 Remote end closed), 改用 baostock
5分钟线(裸 socket, 无 IP 封锁, 已有熔断器+session 复用)。baostock 硬约束: 禁并发、天黑名单、
日配额 ~50k 条。本脚本串行逐股日查询, 幂等可断点续跑。

关键: 用 adjustflag="3"(不复权) 使 5 分钟线价格与 stock_daily 原始 close/pre_close 对齐,
否则前复权缩放后 high 够不到原始涨停价, 封板时间会漏判。

落库 limitup_seal: seal_time(首次封板时间) + break_count(封板后跌破次数, 5分钟粒度近似)。
范围: stock_daily(未复权) 覆盖的 2025-08-13..today, 涨停判定按板块(10/20/30%/ST 5%), 排除 ETF。
"""
import sys, time, sqlite3
sys.path.insert(0, ".")
from src.data.sources.baostock_client import get_minute_history
from src.analysis.limit_up import limit_pct

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def compute_seal(bars, limit_price):
    """bars: list[(day_str, high, low)]。返回 (seal_time, break_count)。"""
    seal_time = None
    breaks = 0
    sealed = False
    for t, h, l in bars:
        if h >= limit_price - 0.01:
            if seal_time is None:
                seal_time = t
            sealed = True
        elif sealed and l < limit_price - 0.01:
            breaks += 1
            sealed = False
    return seal_time, breaks


def main():
    c = sqlite3.connect(DB); c.execute("PRAGMA busy_timeout=5000")
    c.execute("""CREATE TABLE IF NOT EXISTS limitup_seal (
        code TEXT, date TEXT, pre_close REAL, close REAL, change_pct REAL,
        seal_time TEXT, break_count INTEGER, bars INTEGER,
        PRIMARY KEY (code, date))""")

    st_codes = {r[0] for r in c.execute("SELECT code FROM stocks WHERE name LIKE '%ST%'").fetchall()}

    # 涨停 stock-days: 未复权, change_pct>=4.5 粗筛(含 ST 的 5% 涨停), 排除 ETF/基金(5/1 开头), 反推 pre_close。
    # 原 9.5 阈值把 ST/*ST 的 5% 涨停日(change_pct≈5)整体排除 → ST 涨停封板检测永不触发;
    # 精确过滤在下方 `chg >= lim - 0.3`(ST 的 lim=5.0), 粗筛放宽到 4.5 只扩召回不误判。
    rows = c.execute(
        "SELECT code,date,close,change_pct FROM stock_daily "
        "WHERE close>0 AND change_pct>=4.5 "
        "AND code NOT LIKE '5%' AND code NOT LIKE '1%' "
        "ORDER BY date,code").fetchall()

    done = {r[0] for r in c.execute("SELECT code||'|'||date FROM limitup_seal").fetchall()}

    todo = []
    for code, d, clo, chg in rows:
        lim = 5.0 if code in st_codes else limit_pct(code, 0)
        if chg >= lim - 0.3:  # 涨停(封住)
            pre = round(clo / (1 + chg / 100.0), 3)
            if f"{code}|{d}" not in done:
                todo.append((code, d, pre, clo, chg, lim))

    c.close()
    print(f"涨停 stock-days: {len(rows)} 粗筛 -> 精判涨停 {len(todo)} 待补(已跳过 {len(done)})", flush=True)

    conn = sqlite3.connect(DB); conn.execute("PRAGMA busy_timeout=5000")
    n_ok = n_empty = n_fail = 0
    t0 = time.time()
    for i, (code, d, pre, clo, chg, lim) in enumerate(todo):
        limit_price = round(pre * (1 + lim / 100.0), 2)
        try:
            df = get_minute_history(code, d, d, frequency="5", adjustflag="3")
            if df is None or len(df) == 0:
                n_empty += 1
                time.sleep(0.2); continue
            bars = [(r["day"], float(r["high"]), float(r["low"])) for _, r in df.iterrows()]
            seal, breaks = compute_seal(bars, limit_price)
            conn.execute(
                "INSERT OR REPLACE INTO limitup_seal "
                "(code,date,pre_close,close,change_pct,seal_time,break_count,bars) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (code, d, pre, clo, chg, seal, breaks, len(bars)))
            conn.commit()
            n_ok += 1
        except Exception as e:
            n_fail += 1
            if n_fail <= 5:
                print(f"  {code} {d}: {type(e).__name__} {e}", flush=True)
        if (i + 1) % 100 == 0:
            rate = (i + 1) / max(time.time() - t0, 1)
            print(f"  [{i+1}/{len(todo)}] 成功{n_ok} 空{n_empty} 失败{n_fail} ({rate:.1f}股日/s)", flush=True)
        time.sleep(0.2)

    conn.close()
    print(f"\n完成: 成功 {n_ok} / 空 {n_empty} / 失败 {n_fail} | 耗时 {(time.time()-t0)/60:.1f} 分钟", flush=True)


if __name__ == "__main__":
    main()
