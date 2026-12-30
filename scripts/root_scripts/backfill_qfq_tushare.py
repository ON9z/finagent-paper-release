"""前复权日线回补 (Tushare 替代源) — baostock 08-30 起宕机(rs.next() 挂起), 改用 tushare。

与 baostock 版(backfill_qfq_daily.py)的关键差异:
1. 拉取方式: 全市场按交易日拉取 daily/adj_factor/daily_basic (三个接口都支持 trade_date 参数,
   每交易日 ~5300 行, ~0.4s/接口), 而非逐只 pro_bar。
   ⚠️ pro_bar(adj='qfq') 在 2000 积分下实测返回「不复权价」(600519 2024-07-31 得 1421.28=原始价),
   故弃用, 改为本地算 qfq。
2. 本地算 qfq: qfq = 原始价 × adj_factor(T) / adj_factor(该股最新交易日)。
   已对 600519 验证与 baostock 一致 (1318.33 vs 1318.32, 差 0.0006% = 每股常数缩放, 不影响收益)。
3. 单位换算: tushare vol(手)×100→股, amount(千元)×1000→元, 与 baostock schema 对齐。
4. turnover: 从 daily_basic 的 turnover_rate 取 (baostock 版从 qfq 查询的 turn 字段)。

用法:
    python backfill_qfq_tushare.py --init                 # 建临时表
    python backfill_qfq_tushare.py --days 30 --limit 3    # 小窗口测试(先验证正确性)
    python backfill_qfq_tushare.py --days 1500            # 全量回补(~1030交易日, 写临时表)
    python backfill_qfq_tushare.py --commit               # 校验后合并进 stock_daily_qfq
    python backfill_qfq_tushare.py --stats                # 看覆盖率
"""

import argparse
import sys
import sqlite3
import time
from datetime import date, timedelta

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TEMP = "stock_daily_qfq_new"   # 先写临时表, --commit 再合并, 防脏数据污染主表
ADJ = "stock_daily_qfq_adj"    # adj_factor 临时表


def _token() -> str:
    for line in open(".env", encoding="utf-8"):
        if line.startswith("TUSHARE_TOKEN"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("TUSHARE_TOKEN 未在 .env 中找到")


def _pro():
    import tushare as ts
    ts.set_token(_token())
    return ts.pro_api()


def _iso_date(d) -> str:
    d = str(d)
    return f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 and "-" not in d else d


def _strip_code(ts_code: str) -> str:
    return ts_code.split(".")[0]


def _pull(pro, fn, **kw):
    """带重试的接口调用 (限频退避更久, 瞬态错误短退避)。"""
    last = None
    for attempt in range(5):
        try:
            return fn(**kw)
        except Exception as e:
            last = e
            msg = str(e)
            is_rate = ("每分钟" in msg or "访问" in msg or "频率" in msg or "权限" in msg)
            time.sleep((10 if is_rate else 3) * (attempt + 1))
    raise last


def init_tables():
    conn = sqlite3.connect(DB)
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {TEMP} (
            code TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL,
            pre_close REAL, volume REAL, amount REAL, change_pct REAL, turnover REAL,
            PRIMARY KEY (code, date)
        )
    """)
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {ADJ} (
            ts_code TEXT, date TEXT, adj_factor REAL,
            PRIMARY KEY (ts_code, date)
        )
    """)
    conn.commit()
    conn.close()
    print("临时表已就绪")


def _universe(conn) -> set:
    return {r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE close>0")}


def _trading_days(pro, days: int):
    """[today-days, today] 内的交易日列表(升序, YYYYMMDD)。"""
    start = (date.today() - timedelta(days=days)).strftime("%Y%m%d")
    end = date.today().strftime("%Y%m%d")
    cal = _pull(pro, pro.trade_cal, exchange="SSE", start_date=start,
                end_date=end, is_open="1")
    return sorted(cal["cal_date"].tolist())


def backfill(days: int, limit: int, sleep=0.25, fresh: bool = False) -> dict:
    pro = _pro()
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=5000")
    universe = _universe(conn)
    if limit and limit > 0:
        universe = set(sorted(universe)[:limit])
    days_list = _trading_days(pro, days)
    print(f"目标 {len(universe)} 只, 交易日 {len(days_list)} 天 "
          f"({_iso_date(days_list[0])} ~ {_iso_date(days_list[-1])}), 写临时表 {TEMP}")
    if fresh:
        conn.execute(f"DELETE FROM {ADJ}")
        conn.execute(f"DELETE FROM {TEMP}")
        conn.commit()
        print("--fresh: 已清空临时表, 从头回补")
    adj_done = {r[0] for r in conn.execute(f"SELECT DISTINCT date FROM {ADJ}")}
    tmp_done = {r[0] for r in conn.execute(f"SELECT DISTINCT date FROM {TEMP}")}

    # ---- Pass 1: 拉 adj_factor 全历史 → 临时表, 用于算每股最新复权因子 ----
    print("Pass 1/2: 拉取 adj_factor ...")
    for i, d in enumerate(days_list):
        if _iso_date(d) in adj_done:
            continue  # 已回补, 续传跳过 (d 是 YYYYMMDD, adj_done 是 ISO, 原直接比 `d` 永不命中 → 续跑失效)
        df = _pull(pro, pro.adj_factor, trade_date=d)
        if df is None or not len(df):
            continue
        rows = [(r.ts_code, _iso_date(r.trade_date), float(r.adj_factor))
                for r in df.itertuples()]
        conn.executemany(f"INSERT OR REPLACE INTO {ADJ} VALUES (?,?,?)", rows)
        if (i + 1) % 100 == 0:
            conn.commit()
            print(f"  adj_factor [{i+1}/{len(days_list)}]")
        time.sleep(sleep)
    conn.commit()
    n_adj = conn.execute(f"SELECT COUNT(*) FROM {ADJ}").fetchone()[0]
    print(f"adj_factor 累计 {n_adj} 行")

    # 每股最新复权因子 = 该股 max(date) 的 adj_factor
    latest = {r[0]: r[1] for r in conn.execute(
        f"SELECT a.ts_code, a.adj_factor FROM {ADJ} a JOIN "
        f"(SELECT ts_code, MAX(date) md FROM {ADJ} GROUP BY ts_code) b "
        f"ON a.ts_code=b.ts_code AND a.date=b.md")}
    print(f"最新复权因子覆盖 {len(latest)} 只")

    # ---- Pass 2: 拉 daily + daily_basic, 算 qfq, 写临时表 ----
    print("Pass 2/2: 拉取 daily + daily_basic 并算 qfq ...")
    prev_close = {}  # ts_code -> 上一交易日 qfq close (算 pre_close 用)
    total = 0
    for i, d in enumerate(days_list):
        day_iso = _iso_date(d)
        if day_iso in tmp_done:
            continue  # 已回补, 续传跳过 (同 Pass 1: d 是 YYYYMMDD, 须转 ISO 比对)
        daily = _pull(pro, pro.daily, trade_date=d)
        if daily is None or not len(daily):
            continue
        basic = _pull(pro, pro.daily_basic, trade_date=d)
        adj_day = {r[0]: r[1] for r in conn.execute(
            f"SELECT ts_code, adj_factor FROM {ADJ} WHERE date=?", (day_iso,))}
        # turnover_rate(%) → 分数(÷100), 与 baostock _query 的 turn/100 口径一致
        turn = {r.ts_code: round(r.turnover_rate / 100.0, 4)
                for r in basic.itertuples()} if basic is not None and len(basic) else {}

        rows = []
        for r in daily.itertuples():
            code = _strip_code(r.ts_code)
            if code not in universe:
                continue
            al = latest.get(r.ts_code)
            at = adj_day.get(r.ts_code)
            if not al or not at or not r.close or r.close != r.close:
                continue  # 无复权因子/停牌 NaN 跳过
            k = at / al
            close = r.close * k
            pc = prev_close.get(r.ts_code)
            prev_close[r.ts_code] = close
            if pc is None or not pc:
                # 窗口首日无前收: 用原始 pre_close 同因子近似(非除权日误差≈0)
                pc = (r.pre_close or 0) * k
            chg = round((close / pc - 1) * 100, 2) if pc else None
            rows.append((code, day_iso,
                         round(r.open * k, 4), round(r.high * k, 4),
                         round(r.low * k, 4), round(close, 4),
                         round(pc, 4), round(r.vol * 100.0, 2),
                         round(r.amount * 1000.0, 2), chg,
                         turn.get(r.ts_code)))
        if rows:
            conn.executemany(
                f"INSERT OR REPLACE INTO {TEMP} VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
            total += len(rows)
        if (i + 1) % 50 == 0:
            conn.commit()
            print(f"  [{i+1}/{len(days_list)}] {day_iso}: +{len(rows)} 行 (累计 {total})")
        time.sleep(sleep)
    conn.commit()

    n = conn.execute(f"SELECT COUNT(*) FROM {TEMP}").fetchone()[0]
    nc = conn.execute(f"SELECT COUNT(DISTINCT code) FROM {TEMP}").fetchone()[0]
    conn.close()
    print(f"\n完成: 临时表 {TEMP} 累计 {n} 行 / {nc} 只")
    print("下一步: 先抽查校验, 再 --commit 合并进 stock_daily_qfq")
    return {"rows": n, "codes": nc}


def commit():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")
    before = conn.execute("SELECT COUNT(*) FROM stock_daily_qfq").fetchone()[0]
    # 只插入「目标表尚不存在」的 (code,date) 价格行(4 年回补的新增段 2022-07~2024);
    # 已存在的行(2024-2026 日常采集, 与 tushare 差 0.002% 以内)保持不动, 避免覆盖
    # 08-31 估值列 total_mv/circ_mv/pe_ttm/pb(临时表无这 4 列, SELECT * 或 upsert 会置 NULL 毁数据)。
    # 新增行的估值列暂为 NULL, 由 backfill_market_cap.py 后续补(独立任务)。
    conn.execute(f"""
        INSERT OR IGNORE INTO stock_daily_qfq
            (code, date, open, high, low, close, pre_close, volume, amount, change_pct, turnover)
        SELECT code, date, open, high, low, close, pre_close, volume, amount, change_pct, turnover
        FROM {TEMP}
    """)
    conn.commit()
    after = conn.execute("SELECT COUNT(*) FROM stock_daily_qfq").fetchone()[0]
    codes = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily_qfq").fetchone()[0]
    conn.close()
    print(f"合并完成: stock_daily_qfq {before} → {after} 行, {codes} 只")


def stats():
    conn = sqlite3.connect(DB)
    for tbl in ("stock_daily_qfq", TEMP, ADJ):
        try:
            r = conn.execute(f"SELECT COUNT(*), COUNT(DISTINCT code) FROM {tbl}").fetchone()
            print(f"{tbl}: {r[0]} 行 / {r[1]} 只")
        except Exception:
            print(f"{tbl}: (不存在)")
    conn.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Tushare 前复权日线回补")
    p.add_argument("--init", action="store_true")
    p.add_argument("--days", type=int, default=1500)
    p.add_argument("--limit", type=int, default=0, help="只写前 N 只(测试用), 0=全量")
    p.add_argument("--commit", action="store_true")
    p.add_argument("--stats", action="store_true")
    p.add_argument("--fresh", action="store_true", help="清空临时表从头回补(默认续传)")
    args = p.parse_args()

    init_tables()
    if args.stats:
        stats()
    elif args.commit:
        commit()
        stats()
    else:
        backfill(args.days, args.limit, fresh=args.fresh)
