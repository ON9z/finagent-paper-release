#!/usr/bin/env python
"""回补研报评级/目标价: akshare stock_rank_forecast_cninfo(巨潮) → analyst_rating 表。

为什么改用 akshare(替代 tushare report_rc):
  tushare report_rc 是「特色接口」独立限频 10次/小时+10次/天(2000 分也卡死, 08-31 实测),
  998 交易日 ≈ 100 天不可行。akshare 巨潮按日期查全市场评级, 无低档限流(~1.4s/日),
  且字段更全: 多「评级变化」(调高/调低/维持) = 更标准的 analyst revision drift 信号。

数据源口径(08-31 实测):
  - stock_rank_forecast_cninfo(date=YYYYMMDD) 按日期查全市场, 发布日期全=查询日(幂等可用)。
  - 投资评级: 买入/增持/中性/不评级(干净, 4 值)。
  - 评级变化: 维持/未知/调低/调高(调高=上调, 调低=下调, 未知=首次或无前值)。
  - 目标价(上限/下限): 仅 ~30% 行有(近期研报才有, 与 tushare 同口径)。评级覆盖全 4 年。
  - 证券代码 dtype=str 6位带前导零, 勿 int() 否则丢前导零。

点-in-time: 发布日期盘后 → 信号日 shift(1) 由 factor_backtester._asof_join_analyst 处理, 此处只存原始报告日。
遍历: 研报周末/节假日也发, 故按日历日(非交易日)遍历。

用法:
  python scripts/backfill_analyst_rating_akshare.py            # 全量续跑(约 40min)
  python scripts/backfill_analyst_rating_akshare.py --limit 3  # 冒烟: 只跑 3 个日历日
  python scripts/backfill_analyst_rating_akshare.py --start 20260101 --end 20260828  # 近期切片
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_START = "2016-01-01"     # 09-02 回补10年(巨潮已确认2016有680条/日)
MIN_INTERVAL = 1.5               # 秒/调用(巨潮 ~1.4s/日, 留余量 + 反爬缓冲)


def rating_to_score(r) -> float | None:
    """评级字符串 → 分数(1=最看多 .. 4=最看空, 越低越看多)。顺序敏感: 强烈推荐须先于推荐。"""
    if r is None:
        return None
    s = str(r).strip()
    if not s or s == "不评级":
        return None
    for kw in ("强烈推荐", "强推", "买进", "买入"):
        if kw in s:
            return 1.0
    for kw in ("优于大市", "跑赢行业", "增持", "推荐", "审慎推荐", "谨慎推荐", "谨慎增持"):
        if kw in s:
            return 2.0
    for kw in ("区间操作", "中性", "持有", "观望", "跟随", "同步大市", "同步"):
        if kw in s:
            return 3.0
    for kw in ("回避", "减持", "卖出", "弱于大市", "跑输行业"):
        if kw in s:
            return 4.0
    return None


def _f(v):
    try:
        f = float(v)
        return None if f != f else f   # NaN → None
    except (TypeError, ValueError):
        return None


def _calendar_days(start: str, end: str) -> list[str]:
    d = datetime.strptime(start, "%Y-%m-%d").date()
    e = datetime.strptime(end, "%Y-%m-%d").date()
    out = []
    while d <= e:
        out.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)
    return out


def ensure_table(conn: sqlite3.Connection):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS analyst_rating (
            code TEXT NOT NULL,
            report_date TEXT NOT NULL,
            org_name TEXT,
            rating TEXT,
            rating_score REAL,
            max_price REAL,
            min_price REAL,
            quarter TEXT
        )""")
    # 幂等加列: rating_change(评级变化 调高/调低/维持/未知)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(analyst_rating)")}
    if "rating_change" not in cols:
        conn.execute("ALTER TABLE analyst_rating ADD COLUMN rating_change TEXT")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_analyst_rating ON analyst_rating(code, report_date)")
    conn.commit()


def already_done(conn: sqlite3.Connection, day: str) -> bool:
    n = conn.execute(
        "SELECT COUNT(*) FROM analyst_rating WHERE report_date=?", (day,)).fetchone()[0]
    return n > 0


def fetch_day(day: str) -> list[tuple]:
    """拉某日历日全市场研报 → [(code, report_date, org, rating, score, max, min, rating_change)]。"""
    import akshare as ak
    df = ak.stock_rank_forecast_cninfo(date=day.replace("-", ""))
    if df is None or df.empty:
        return []
    out = []
    for _, r in df.iterrows():
        code = str(r.get("证券代码", "")).strip()
        if not code or not code.isdigit():
            continue
        rating = r.get("投资评级")
        out.append((code, day, r.get("研究机构简称"), rating,
                    rating_to_score(rating),
                    _f(r.get("目标价格-上限")), _f(r.get("目标价格-下限")),
                    r.get("评级变化")))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 个日历日(0=全量)")
    ap.add_argument("--start", type=str, default=DEFAULT_START, help="起始日 YYYY-MM-DD")
    ap.add_argument("--end", type=str, default="", help="结束日 YYYY-MM-DD(空=今天)")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    end = args.end or datetime.now().strftime("%Y-%m-%d")
    days = _calendar_days(args.start, end)

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")
    ensure_table(conn)
    todo = [d for d in days if not already_done(conn, d)]
    if args.limit:
        todo = todo[:args.limit]
    print(f"日历日 {len(days)} 个, 待回补 {len(todo)} 个  @ {datetime.now():%Y-%m-%d %H:%M:%S}",
          flush=True)

    ins = ("INSERT INTO analyst_rating "
           "(code, report_date, org_name, rating, rating_score, max_price, min_price, rating_change) "
           "VALUES (?,?,?,?,?,?,?,?)")
    done = skipped = failed = 0
    t0 = time.time()
    for i, day in enumerate(todo):
        try:
            rows = fetch_day(day)
            if rows:
                conn.executemany(ins, rows)
                conn.commit()
                done += 1
            else:
                skipped += 1
        except Exception as e:
            failed += 1
            es = str(e)
            if failed <= 10 or failed % 50 == 0:
                print(f"  ✗ {day}: {type(e).__name__} {es[:80]}", flush=True)
            time.sleep(5.0)   # 出错退避, 避免撞反爬
            continue
        if (i + 1) % 30 == 0:
            el = (time.time() - t0) / 60
            print(f"  进度 {i+1}/{len(todo)} done={done} skip={skipped} fail={failed} "
                  f"({el:.0f}min, 预估剩余 {(len(todo)-i-1)*MIN_INTERVAL/60:.0f}min) @ {datetime.now():%H:%M:%S}",
                  flush=True)
        time.sleep(MIN_INTERVAL)

    print(f"完成: done={done} skip={skipped} fail={failed} 耗时 {(time.time()-t0)/60:.1f}min", flush=True)
    conn.close()


if __name__ == "__main__":
    main()
