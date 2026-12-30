"""Baostock 估值交叉验证 — 日线估值(peTTM/pbMRQ/psTTM/pcfNcfTTM/isST) 对 Tencent 估值做第二来源校验。

Tencent collect_valuation.py 落 valuation_daily (PE/PB/市值/换手率)。Baostock 日线自带
peTTM/pbMRQ/psTTM/pcfNcfTTM/isST, 免费独立来源。本脚本对同一目标宇宙(持仓+成交额Top50)
拉 Baostock 估值落库, 并与 Tencent 估值交叉验证(PE 偏差>30% 时告警), 及时发现估值异常。

目标宇宙与 collect_valuation 一致(~60 只), 每只 1 请求 ≈ 60 请求/天(预算 0.1%)。
串行 + 0.15s 间隔, 遵守 Baostock 禁并发约束。

落库: market_data.db 的 valuation_baostock_daily 表
用法:
    python collect_valuation_baostock.py              # 采集 + 交叉验证打印
    python collect_valuation_baostock.py --init       # 初始化表
"""

import sys
import sqlite3
import time
from datetime import date, timedelta

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def init_table():
    conn = sqlite3.connect(DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS valuation_baostock_daily (
            symbol TEXT, date TEXT, close REAL,
            pe_ttm REAL, pb REAL, ps_ttm REAL, pcf_ncf REAL, is_st INTEGER,
            PRIMARY KEY (symbol, date)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_vbd_date ON valuation_baostock_daily(date)")
    conn.commit()
    conn.close()
    print("表 valuation_baostock_daily 已就绪")


def get_target_symbols() -> list[str]:
    """采集目标: 持仓 + 活跃池(成交额 Top50), 与 collect_valuation.py 一致。"""
    conn = sqlite3.connect(DB)
    symbols = set()
    for r in conn.execute("SELECT DISTINCT symbol FROM sim_positions WHERE total_qty>0"):
        symbols.add(r[0])
    for r in conn.execute(
        "SELECT code FROM stock_daily WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
        "AND close>0 AND amount>10000000 AND code NOT LIKE '5%' AND code NOT LIKE '1%' "
        "ORDER BY amount DESC LIMIT 50"):
        symbols.add(r[0])
    conn.close()
    return sorted(symbols)


def collect(max_rss_mb: float = 1024.0) -> dict:
    from src.data.sources.baostock_client import get_valuation_history

    symbols = get_target_symbols()
    print(f"目标 {len(symbols)} 只, 拉取 Baostock 估值 (RSS 上限 {max_rss_mb:.0f} MB)...")
    # 近 5 个自然日窗口, 取最新一条(盘后 Baostock 当日估值可能尚未入库)
    start = (date.today() - timedelta(days=5)).strftime("%Y-%m-%d")
    end = date.today().strftime("%Y-%m-%d")

    try:
        import psutil
        _proc = psutil.Process()
        _rss = lambda: _proc.memory_info().rss / (1024 * 1024)
    except Exception:  # psutil absent: keep collecting, just no guard
        _rss = None

    conn = sqlite3.connect(DB)
    stored = failed = 0
    peak = 0.0
    aborted = None
    for sym in symbols:
        if _rss is not None:
            rss = _rss()
            peak = max(peak, rss)
            if rss > max_rss_mb:
                # Commit what is already done, then stop instead of growing
                # until the machine swaps or the OS kills the process.
                aborted = f"rss {rss:.0f} MB > {max_rss_mb:.0f} MB"
                break
        try:
            df = get_valuation_history(sym, start, end)
            if df is None or len(df) == 0:
                failed += 1
                continue
            r = df.iloc[-1]  # 最新一条
            conn.execute(
                """INSERT OR REPLACE INTO valuation_baostock_daily
                   (symbol, date, close, pe_ttm, pb, ps_ttm, pcf_ncf, is_st)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (sym, r["date"], r["close"], r["pe_ttm"], r["pb"],
                 r["ps_ttm"], r["pcf_ncf"], r["is_st"]))
            stored += 1
        except Exception as e:
            print(f"  {sym}: 失败 {e}")
            failed += 1
        time.sleep(0.15)  # 串行 + 间隔

    conn.commit()
    conn.close()
    if aborted:
        print(f"\n[ABORT] {aborted}; 已落盘 {stored} 条, 剩余跳过")
    print(f"\nBaostock 估值采集: {stored} 成功, {failed} 失败"
          + (f", peak RSS {peak:.0f} MB" if _rss is not None else ""))
    return {"stored": stored, "failed": failed, "peak_rss_mb": round(peak, 1),
            "aborted": aborted}


def cross_check() -> int:
    """与 Tencent valuation_daily 交叉验证, 返回 PE 偏差>30% 的股票数。"""
    conn = sqlite3.connect(DB)
    rows = conn.execute("""
        SELECT b.symbol, b.date, b.pe_ttm, t.pe_ttm
        FROM valuation_baostock_daily b
        JOIN valuation_daily t ON t.symbol=b.symbol AND t.date=b.date
        WHERE b.pe_ttm>0 AND t.pe_ttm>0
    """).fetchall()
    conn.close()
    if not rows:
        print("  (无重叠数据可比对: 需先跑 collect_valuation.py 积累 Tencent 估值)")
        return 0
    bad = 0
    print(f"\n交叉验证 {len(rows)} 只 (Baostock PE vs Tencent PE):")
    for sym, d, bp, tp in rows:
        dev = abs(bp - tp) / tp
        flag = "[!]" if dev > 0.3 else ""
        if dev > 0.3:
            bad += 1
            print(f"  {flag} {sym}: Baostock {bp:.1f} vs Tencent {tp:.1f} (偏差 {dev*100:.0f}%)")
    if bad == 0:
        print("  [OK] 无显著偏差(>30%)")
    else:
        print(f"  {bad} 只 PE 偏差>30%, 建议核查")
    return bad


if __name__ == "__main__":
    print(f"=== Baostock 估值交叉验证 {date.today()} ===")
    max_rss = 1024.0
    argv = list(sys.argv[1:])
    if "--max-rss-mb" in argv:
        idx = argv.index("--max-rss-mb")
        try:
            max_rss = float(argv[idx + 1])
        except (IndexError, ValueError):
            print("error: --max-rss-mb needs a number", file=sys.stderr)
            raise SystemExit(2)
    if "--init" in argv:
        init_table()
    else:
        init_table()
        result = collect(max_rss_mb=max_rss)
        if result.get("aborted"):
            # Memory guard tripped: the day's data is partial; make the task
            # failure visible instead of a clean-looking 0/50 run.
            raise SystemExit(3)
        cross_check()
