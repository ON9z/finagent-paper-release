"""M1 数据域扩展: 前复权日线(价格 + 估值)回补到 2018-01-01。

解决 coverage_report 的「数据域截断」(无 2018/2020) + 顺带填「估值缺口」
(2022-2023 total_mv 只 34%, 2024 60% —— 根因同 backfill_qfq_tushare.py 只落价格
不落 daily_basic 估值, 估值靠另一个不完整的脚本)。

关键(与 backfill_qfq_tushare.py 的差异):
1. 宇宙 = stocks 表全 A 股(活跃 + 退市 + 北交所), 剔 ETF/基金(5/1 前缀)。
   旧脚本宇宙 = stock_daily 快照 → 幸存者偏差(退市票缺失) + 北交所缺失。
2. 逐交易日拉 daily/adj_factor/daily_basic, 本地算 qfq, 且把 daily_basic 的
   total_mv/circ_mv/pe_ttm/pb 一并落库(旧脚本只落 turnover)。
3. --commit 分两步: (a) INSERT OR IGNORE 价格+估值(新增 2018-2022 行);
   (b) UPDATE 回填 NULL 估值(填 2022-2023 旧行缺口)。

qfq 口径同 backfill_qfq_tushare.py: qfq = 原始价 × adj_factor(T) / adj_factor(该股最新)。

用法:
    python backfill_qfq_2018.py --plan          # 预览窗口/交易日数
    python backfill_qfq_2018.py --backfill      # 回补(可续跑, 后台)
    python backfill_qfq_2018.py --commit        # 合并 + 回填估值
    python backfill_qfq_2018.py --stats         # 覆盖率
"""
import argparse
import sqlite3
import sys
import time
from datetime import datetime

sys.path.insert(0, ".")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TMP = "stock_daily_qfq_2018_tmp"
ADJ = "stock_daily_qfq_2018_adj"
START = "20160101"   # 10 年(2016 起, 用户 09-02 指令「所有数据回补 10 年」)
END = datetime.now().strftime("%Y%m%d")  # 原硬编码 "20260901" → 09-01 后停更


def _token() -> str:
    for line in open(".env", encoding="utf-8"):
        if line.startswith("TUSHARE_TOKEN"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("TUSHARE_TOKEN 未在 .env 中找到")


def _pro():
    import tushare as ts
    ts.set_token(_token())
    return ts.pro_api()


def _iso(d) -> str:
    d = str(d)
    return f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 and "-" not in d else d


def _strip(ts_code: str) -> str:
    return ts_code.split(".")[0]


def _pull(pro, fn, **kw):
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
        CREATE TABLE IF NOT EXISTS {TMP} (
            code TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL,
            pre_close REAL, volume REAL, amount REAL, change_pct REAL, turnover REAL,
            total_mv REAL, circ_mv REAL, pe_ttm REAL, pb REAL,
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


def _universe(conn) -> set:
    # 全 A 股(活跃 + 退市 + 北交所), 剔 ETF/基金(5/1 前缀)
    return {r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stocks "
        "WHERE code NOT LIKE '5%' AND code NOT LIKE '1%'")}


def _trading_days(pro):
    cal = _pull(pro, pro.trade_cal, exchange="SSE", start_date=START,
                end_date=END, is_open="1")
    return sorted(cal["cal_date"].tolist())


def backfill(sleep=0.25, limit=0):
    pro = _pro()
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")
    universe = _universe(conn)
    days = _trading_days(pro)
    if limit:
        days = days[:limit]
    print(f"宇宙 {len(universe)} 只; 交易日 {len(days)} 天 ({_iso(days[0])} ~ {_iso(days[-1])})")

    adj_done = {r[0] for r in conn.execute(f"SELECT DISTINCT date FROM {ADJ}")}
    tmp_done = {r[0] for r in conn.execute(f"SELECT DISTINCT date FROM {TMP}")}

    # Pass 1: adj_factor
    print("Pass 1/2: adj_factor ...")
    for i, d in enumerate(days):
        if _iso(d) in adj_done:   # 09-02 修: days 是 YYYYMMDD, adj_done 是 YYYY-MM-DD, 必须 _iso 对齐
            continue
        df = _pull(pro, pro.adj_factor, trade_date=d)
        if df is None or not len(df):
            continue
        rows = [(r.ts_code, _iso(r.trade_date), float(r.adj_factor))
                for r in df.itertuples()]
        conn.executemany(f"INSERT OR REPLACE INTO {ADJ} VALUES (?,?,?)", rows)
        if (i + 1) % 100 == 0:
            conn.commit()
            print(f"  adj [{i+1}/{len(days)}]")
        time.sleep(sleep)
    conn.commit()
    print(f"adj_factor 累计 {conn.execute(f'SELECT COUNT(*) FROM {ADJ}').fetchone()[0]} 行")

    latest = {r[0]: r[1] for r in conn.execute(
        f"SELECT a.ts_code, a.adj_factor FROM {ADJ} a JOIN "
        f"(SELECT ts_code, MAX(date) md FROM {ADJ} GROUP BY ts_code) b "
        f"ON a.ts_code=b.ts_code AND a.date=b.md")}
    print(f"最新复权因子 {len(latest)} 只")

    # Pass 2: daily + daily_basic → qfq 价格 + 估值
    print("Pass 2/2: daily + daily_basic → qfq 价格 + 估值 ...")
    prev_close = {}
    total = 0
    for i, d in enumerate(days):
        day_iso = _iso(d)
        if day_iso in tmp_done:   # 09-02 修: 同上, YYYYMMDD vs YYYY-MM-DD 对齐
            continue
        daily = _pull(pro, pro.daily, trade_date=d)
        if daily is None or not len(daily):
            continue
        basic = _pull(pro, pro.daily_basic, trade_date=d)
        adj_day = {r[0]: r[1] for r in conn.execute(
            f"SELECT ts_code, adj_factor FROM {ADJ} WHERE date=?", (day_iso,))}
        val = {r.ts_code: (r.turnover_rate, r.total_mv, r.circ_mv, r.pe_ttm, r.pb)
               for r in basic.itertuples()} if basic is not None and len(basic) else {}

        rows = []
        for r in daily.itertuples():
            code = _strip(r.ts_code)
            if code not in universe:
                continue
            al = latest.get(r.ts_code)
            at = adj_day.get(r.ts_code)
            if not al or not at or not r.close or r.close != r.close:
                continue
            k = at / al
            close = r.close * k
            pc = prev_close.get(r.ts_code)
            prev_close[r.ts_code] = close
            if pc is None or not pc:
                pc = (r.pre_close or 0) * k
            chg = round((close / pc - 1) * 100, 2) if pc else None
            v = val.get(r.ts_code)
            turn = round(v[0] / 100.0, 4) if v else None
            rows.append((code, day_iso,
                         round(r.open * k, 4), round(r.high * k, 4),
                         round(r.low * k, 4), round(close, 4), round(pc, 4),
                         round(r.vol * 100.0, 2), round(r.amount * 1000.0, 2), chg, turn,
                         v[1] if v else None, v[2] if v else None,
                         v[3] if v else None, v[4] if v else None))
        if rows:
            conn.executemany(
                f"INSERT OR REPLACE INTO {TMP} VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
            total += len(rows)
        if (i + 1) % 50 == 0:
            conn.commit()
            print(f"  [{i+1}/{len(days)}] {day_iso}: +{len(rows)} 行 (累计 {total})")
        time.sleep(sleep)
    conn.commit()
    n = conn.execute(f"SELECT COUNT(*) FROM {TMP}").fetchone()[0]
    nc = conn.execute(f"SELECT COUNT(DISTINCT code) FROM {TMP}").fetchone()[0]
    conn.close()
    print(f"\n临时表 {TMP}: {n} 行 / {nc} 只")


def commit():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")
    before = conn.execute("SELECT COUNT(*) FROM stock_daily_qfq").fetchone()[0]
    # (a) 新增 2018-2022 行(含估值)
    conn.execute(f"""
        INSERT OR IGNORE INTO stock_daily_qfq
            (code,date,open,high,low,close,pre_close,volume,amount,change_pct,turnover,
             total_mv,circ_mv,pe_ttm,pb)
        SELECT code,date,open,high,low,close,pre_close,volume,amount,change_pct,turnover,
               total_mv,circ_mv,pe_ttm,pb FROM {TMP}
    """)
    conn.commit()
    # (b) 回填 NULL 估值(填 2022-2023 旧行缺口)
    conn.execute(f"""
        UPDATE stock_daily_qfq AS t SET
            total_mv = COALESCE(t.total_mv, (SELECT s.total_mv FROM {TMP} s WHERE s.code=t.code AND s.date=t.date)),
            circ_mv  = COALESCE(t.circ_mv,  (SELECT s.circ_mv  FROM {TMP} s WHERE s.code=t.code AND s.date=t.date)),
            pe_ttm   = COALESCE(t.pe_ttm,   (SELECT s.pe_ttm   FROM {TMP} s WHERE s.code=t.code AND s.date=t.date)),
            pb       = COALESCE(t.pb,       (SELECT s.pb       FROM {TMP} s WHERE s.code=t.code AND s.date=t.date))
        WHERE t.total_mv IS NULL OR t.circ_mv IS NULL OR t.pe_ttm IS NULL OR t.pb IS NULL
    """)
    conn.commit()
    after = conn.execute("SELECT COUNT(*) FROM stock_daily_qfq").fetchone()[0]
    codes = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily_qfq").fetchone()[0]
    conn.close()
    print(f"合并完成: stock_daily_qfq {before} → {after} 行, {codes} 只")


def stats():
    conn = sqlite3.connect(DB)
    print("== stock_daily_qfq total_mv/pe 覆盖按年 ==")
    for r in conn.execute("""SELECT substr(date,1,4) yr, COUNT(*) rows,
        SUM(CASE WHEN total_mv IS NOT NULL THEN 1 ELSE 0 END) tm,
        SUM(CASE WHEN pe_ttm IS NOT NULL THEN 1 ELSE 0 END) pe
        FROM stock_daily_qfq GROUP BY yr ORDER BY yr"""):
        print(f"  {r[0]}: 行{r[1]:>8}  total_mv {r[2]/r[1]*100:.0f}%  pe_ttm {r[3]/r[1]*100:.0f}%")
    conn.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="M1 前复权日线(价格+估值)回补到 2018")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--backfill", action="store_true")
    p.add_argument("--commit", action="store_true")
    p.add_argument("--stats", action="store_true")
    p.add_argument("--limit", type=int, default=0, help="只跑前 N 交易日(试跑), 0=全量")
    args = p.parse_args()

    init_tables()
    if args.plan:
        pro = _pro()
        days = _trading_days(pro)
        conn = sqlite3.connect(DB)
        print(f"交易日 {len(days)} 天 ({_iso(days[0])} ~ {_iso(days[-1])}), 宇宙 {len(_universe(conn))} 只")
        conn.close()
    elif args.stats:
        stats()
    elif args.commit:
        commit()
        stats()
    else:
        backfill(limit=args.limit)
