"""回补缺失宇宙(退市票 + 北交所)到 stock_daily_qfq + 补全 stocks 元数据。

解决 coverage_report.py 发现的四类缺失机制里的两个「数据正确性」根因:
  M2 幸存者偏差: 退市票从回测宇宙消失(原 qfq 回补宇宙只取 stock_daily 当前活跃票)。
       tushare stock_basic 显示退市票 339 只, 其中 2022-2026(回测窗口内) 193 只。
  M3 板块缺失: 北交所(BSE)整板缺席(原回补宇宙未含 .BJ)。

同一根因: 回补宇宙 = stock_daily 快照, 而非全市场股票清单。修法 = 从 tushare stock_basic 拉
全宇宙(L+D), 找出 qfq 缺失的 code, 逐只回补 qfq 日线(价格 + 估值列), 并把 list_date/delist_date
/market 元数据补进 stocks 表(现在只登记 99 只退市 + 537 只 list_date)。

qfq 口径与 backfill_qfq_tushare.py 一致: qfq = 原始价 × adj_factor(T) / adj_factor(该股最新)。

用法:
  python backfill_qfq_universe.py --plan        # 只看会回补多少只(不写库)
  python backfill_qfq_universe.py --backfill    # 回补缺失宇宙 + 补元数据
  python backfill_qfq_universe.py --stats       # 回补后覆盖率
"""
import argparse
import sqlite3
import sys
import time
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2022-07-21"   # 与现有 qfq 窗口对齐; 扩 2018 是独立任务(M1)
END_DATE = datetime.now().strftime("%Y%m%d")  # 原硬编码 "20260901" → 09-01 后估值列(total_mv/circ_mv/pe/pb)停更


def _token() -> str:
    for line in open(".env", encoding="utf-8"):
        if line.startswith("TUSHARE_TOKEN"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("TUSHARE_TOKEN 未在 .env 中找到")


def _pro():
    import tushare as ts
    ts.set_token(_token())
    return ts.pro_api()


def _pull(fn, **kw):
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


def _iso(d) -> str:
    d = str(d)
    return f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 and "-" not in d else d


def get_full_universe(pro):
    """全市场股票(L 上市 + D 退市), 返回 DataFrame[code,ts_code,name,exchange,list_date,delist_date,list_status]。"""
    frames = []
    for ls in ("L", "D", "P"):
        df = _pull(pro.stock_basic, list_status=ls,
                   fields="ts_code,symbol,name,market,list_date,list_status,delist_date")
        if df is not None and len(df):
            frames.append(df)
    uni = __import__("pandas").concat(frames, ignore_index=True)
    uni = uni.drop_duplicates("ts_code", keep="last")
    uni["code"] = uni["ts_code"].str.split(".").str[0]
    uni["exchange"] = uni["ts_code"].str.split(".").str[1]
    uni["list_date"] = uni["list_date"].fillna("").map(lambda d: _iso(d) if d else "")
    uni["delist_date"] = uni["delist_date"].fillna("").map(lambda d: _iso(d) if d else "")
    return uni


def update_stocks_metadata(conn, uni):
    """把 tushare 全宇宙的 list_date/delist_date/market/name 补进 stocks 表(仅更新已有+插入缺失)。"""
    rows = [(r["code"], r["name"], r["exchange"], r["list_date"] or None,
             r["delist_date"] or None) for _, r in uni.iterrows()]
    n_ins = n_upd = 0
    for code, name, exchange, list_date, delist_date in rows:
        cur = conn.execute("SELECT code FROM stocks WHERE code=?", (code,)).fetchone()
        if cur is None:
            conn.execute(
                "INSERT INTO stocks(code,name,market,list_date,delist_date,updated_at) "
                "VALUES(?,?,?,?,?,datetime('now','localtime'))",
                (code, name, exchange, list_date, delist_date))
            n_ins += 1
        else:
            conn.execute(
                "UPDATE stocks SET name=COALESCE(?,name), market=COALESCE(?,market), "
                "list_date=COALESCE(?,list_date), delist_date=COALESCE(?,delist_date), "
                "updated_at=datetime('now','localtime') WHERE code=?",
                (name, exchange, list_date, delist_date, code))
            n_upd += 1
    conn.commit()
    print(f"stocks 元数据: 插入 {n_ins} 只, 更新 {n_upd} 只")
    return n_ins, n_upd


def _qfq_for_code(pro, ts_code: str, code: str, since: str):
    """逐只拉 daily + adj_factor + daily_basic, 算 qfq, 返回 row 元组列表(与 stock_daily_qfq 列对齐)。"""
    daily = _pull(pro.daily, ts_code=ts_code, start_date=since.replace("-", ""), end_date=END_DATE)
    adj = _pull(pro.adj_factor, ts_code=ts_code, start_date=since.replace("-", ""), end_date=END_DATE)
    basic = _pull(pro.daily_basic, ts_code=ts_code, start_date=since.replace("-", ""), end_date=END_DATE)

    if daily is None or not len(daily) or adj is None or not len(adj):
        return []
    daily = daily.sort_values("trade_date")
    adj = adj.sort_values("trade_date")
    latest_adj = float(adj["adj_factor"].iloc[-1])
    adj_map = dict(zip(adj["trade_date"], adj["adj_factor"]))
    basic_map = {}
    if basic is not None and len(basic):
        basic_map = {r.trade_date: r for r in basic.itertuples()}

    rows = []
    prev_close = None
    for r in daily.itertuples():
        td = r.trade_date
        af = adj_map.get(td)
        if af is None or not r.close or r.close != r.close:
            prev_close = None  # 停牌/缺复权因子 → 断链
            continue
        k = af / latest_adj
        close = r.close * k
        if prev_close is None or not prev_close:
            pc = (r.pre_close or 0) * k
        else:
            pc = prev_close
        chg = round((close / pc - 1) * 100, 2) if pc else None
        b = basic_map.get(td)
        rows.append((
            code, _iso(td),
            round(r.open * k, 4), round(r.high * k, 4),
            round(r.low * k, 4), round(close, 4), round(pc, 4),
            round(r.vol * 100.0, 2), round(r.amount * 1000.0, 2), chg,
            round(b.turnover_rate / 100.0, 4) if b is not None else None,
            b.total_mv if b is not None else None,
            b.circ_mv if b is not None else None,
            b.pe_ttm if b is not None else None,
            b.pb if b is not None else None,
        ))
        prev_close = close
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--backfill", action="store_true")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="只回补前 N 只(测试), 0=全量")
    args = ap.parse_args()

    pro = _pro()
    uni = get_full_universe(pro)
    n_l = int((uni["list_status"] == "L").sum())
    n_d = int((uni["list_status"] == "D").sum())
    print(f"tushare 全宇宙: {len(uni)} 只 (L={n_l}, D={n_d})")
    # 回测窗口内退市票
    dl = uni[(uni["list_status"] == "D") & (uni["delist_date"] >= SINCE)]
    bse = uni[uni["exchange"] == "BJ"]
    print(f"  回测窗口内退市票: {len(dl)} 只; 北交所: {len(bse)} 只")

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")
    have = {r[0] for r in conn.execute("SELECT DISTINCT code FROM stock_daily_qfq")}
    missing = uni[~uni["code"].isin(have)].copy()
    print(f"  qfq 已有 {len(have)} 只; 缺失 {len(missing)} 只")
    miss_dl = missing[missing["list_status"] == "D"]
    miss_bse = missing[missing["exchange"] == "BJ"]
    print(f"    其中退市 {len(miss_dl)} 只, 北交所 {len(miss_bse)} 只")

    # 只回补「窗口内有交易」的票: 上市(L) 或 窗口内退市(delist_date >= SINCE)。
    # 2022-07 前就退市的票(约 190 只)在窗口内无交易日, 跳过省 API 调用。
    in_window_delisted = (missing["list_status"] == "D") & (missing["delist_date"] >= SINCE)
    missing = missing[(missing["list_status"] == "L") | in_window_delisted].copy()
    print(f"  过滤后实际回补 {len(missing)} 只 (L={int((missing['list_status']=='L').sum())}, "
          f"窗口内退市={int(in_window_delisted.sum())})")

    if args.stats:
        conn.close()
        return

    if args.plan:
        conn.close()
        return

    if args.backfill:
        # 1) 补元数据
        update_stocks_metadata(conn, uni)
        # 2) 回补缺失宇宙
        codes = sorted(missing["ts_code"].tolist())
        if args.limit:
            codes = codes[:args.limit]
        print(f"开始回补 {len(codes)} 只缺失股票 (窗口 {SINCE}+)...")
        total = 0
        n_ok = 0
        for i, ts_code in enumerate(codes):
            code = ts_code.split(".")[0]
            rows = _qfq_for_code(pro, ts_code, code, SINCE)
            if rows:
                conn.executemany(
                    "INSERT OR IGNORE INTO stock_daily_qfq "
                    "(code,date,open,high,low,close,pre_close,volume,amount,change_pct,turnover,"
                    "total_mv,circ_mv,pe_ttm,pb) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
                conn.commit()
                n_ok += 1
                total += len(rows)
            if (i + 1) % 25 == 0:
                print(f"  [{i+1}/{len(codes)}] 完成 {n_ok} 只 / {total} 行")
            time.sleep(0.25)
        conn.commit()
        print(f"完成: {n_ok} 只 / {total} 行 回补进 stock_daily_qfq")
        n_qfq = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily_qfq").fetchone()[0]
        n_del = conn.execute("SELECT COUNT(*) FROM stocks WHERE delist_date IS NOT NULL AND delist_date!=''").fetchone()[0]
        n_list = conn.execute("SELECT COUNT(*) FROM stocks WHERE list_date IS NOT NULL AND list_date!=''").fetchone()[0]
        print(f"qfq 现在 {n_qfq} 只; stocks 退市登记 {n_del} 只 / list_date 登记 {n_list} 只")
        conn.close()


if __name__ == "__main__":
    main()
