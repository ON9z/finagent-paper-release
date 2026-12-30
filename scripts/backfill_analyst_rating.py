#!/usr/bin/env python
"""回补研报评级/目标价: tushare report_rc → analyst_rating 表(妙想 MCP 家族1「研报评级」结构化源)。

为什么: 妙想 MCP 探针确认研报评级是「最高增量」新家族([[finagent-miaoxiang-mcp]] P0)。
analyst revision drift(评级上调后漂移)是学术上扎实的信号, 与已验证的 dt_inst_net 龙虎榜
同属「稀疏机构事件」家族——但 PandaAI/baostock/akshare 都没有, 只有 tushare report_rc 有。
目标价上行空间 (max_price-close)/close 也是研报侧独有的前瞻信号。

数据源口径(08-31 实测):
  - report_rc 权限 OK, 但硬限流 1次/分钟(「频率超标」)。
  - 全市场按日期查询可用: 单日 ~1106 行/205 股(无需逐股, 1 次调用拉全市场)。
  - 可用字段: `rating`(干净评级字符串: 买入/增持/中性/区间操作/推荐/强烈推荐...),
    `max_price`/`min_price`(干净目标价区间, 元)。⚠ `op_rt`/`op_pr`/`tp` 是缩放出错的数值,
    如 tp=5725400(目标价不可能是570万), 跳过不用。
  - report_date 是研报发布日期(盘后) → 因子里 shift(1) 口径, 与龙虎榜同源铁律。

回补窗口: 2022-07-21(qfq 起点) ~ 今天。全市场单日 1 次调用, 1/min → 4年 ~1000 交易日 ≈ 17h。
幂等续跑: 某 report_date 已有行则跳过。

用法:
  python scripts/backfill_analyst_rating.py            # 全量续跑(约17h, 建议后台)
  python scripts/backfill_analyst_rating.py --limit 3  # 冒烟: 只跑 3 个交易日
  python scripts/backfill_analyst_rating.py --start 20260101 --end 20260828  # 近期切片
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time
from datetime import datetime

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_START = "2022-07-21"     # qfq 数据起点(对齐 factor 系统)
MIN_INTERVAL = 360.0             # 秒/调用(10次/小时=360s/次, 留余量); ⚠实际限流=10次/小时+10次/天, 非 1/min
RATE_BACKOFF = 3600.0            # 撞「次/小时」退避 1 小时(等小时窗口重置)
DAILY_LIMIT = 10                 # report_rc 免费档每日 10 次, 撞「次/天」或跑满即当日停止(明早续跑)


# ⚠ 2026-10-08：原来是裸 open(".env") —— ⛔ cwd 相关（cwd≠仓根时抛「未在 .env 找到」，
#   现象像「token 没配」而不是「路径没找对」）。⇒ 锚定【项目根】（口径 `A-5e` D）。
_ENV_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")


def _load_token() -> str:
    for line in open(_ENV_FILE, encoding="utf-8"):
        if line.startswith("TUSHARE_TOKEN="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("TUSHARE_TOKEN 未在 .env 找到")


def _map_code(ts_code: str) -> str:
    return ts_code.split(".")[0]


def rating_to_score(r) -> float | None:
    """评级字符串 → 分数(1=最看多 .. 5=最看空, 越低越看多)。顺序敏感: 强烈推荐须先于推荐。"""
    if r is None:
        return None
    s = str(r).strip()
    if not s:
        return None
    # 1 = 买入级(最看多)
    for kw in ("强烈推荐", "强推", "买进", "买入"):
        if kw in s:
            return 1.0
    # 2 = 增持/推荐级(偏看多)
    for kw in ("优于大市", "跑赢行业", "增持", "推荐", "审慎推荐", "谨慎推荐", "谨慎增持"):
        if kw in s:
            return 2.0
    # 3 = 中性
    for kw in ("区间操作", "中性", "持有", "观望", "跟随", "同步大市", "同步"):
        if kw in s:
            return 3.0
    # 4 = 看空(减持/回避/卖出)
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


def trading_days(pro, start: str, end: str) -> list[str]:
    df = pro.trade_cal(exchange="SSE", start_date=start, end_date=end, is_open="1")
    days = sorted(str(d) for d in df["cal_date"].tolist())
    return [f"{d[:4]}-{d[4:6]}-{d[6:]}" for d in days]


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
    conn.execute("CREATE INDEX IF NOT EXISTS idx_analyst_rating ON analyst_rating(code, report_date)")
    conn.commit()


def already_done(conn: sqlite3.Connection, day: str) -> bool:
    n = conn.execute(
        "SELECT COUNT(*) FROM analyst_rating WHERE report_date=?", (day,)).fetchone()[0]
    return n > 0


def fetch_day(pro, day: str) -> list[tuple]:
    """拉某交易日全市场研报 → [(code, report_date, org_name, rating, rating_score, max_price, min_price, quarter)]。"""
    td = day.replace("-", "")
    df = pro.report_rc(start_date=td, end_date=td)
    if df is None or df.empty:
        return []
    out = []
    for _, r in df.iterrows():
        code = _map_code(str(r.get("ts_code", "")))
        if not code or not code.isdigit():
            continue
        rating = r.get("rating")
        score = rating_to_score(rating)
        out.append((code, day, r.get("org_name"), rating, score,
                    _f(r.get("max_price")), _f(r.get("min_price")), r.get("quarter")))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 个交易日(0=全量)")
    ap.add_argument("--start", type=str, default=DEFAULT_START, help="起始日 YYYY-MM-DD")
    ap.add_argument("--end", type=str, default="", help="结束日 YYYY-MM-DD(空=今天)")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    import tushare as ts
    ts.set_token(_load_token())
    pro = ts.pro_api()

    end = args.end or datetime.now().strftime("%Y-%m-%d")
    days = trading_days(pro, args.start.replace("-", ""), end.replace("-", ""))

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")
    ensure_table(conn)
    todo = [d for d in days if not already_done(conn, d)]
    if args.limit:
        todo = todo[:args.limit]
    print(f"交易日 {len(days)} 个, 待回补 {len(todo)} 个  @ {datetime.now():%Y-%m-%d %H:%M:%S}",
          flush=True)

    ins = ("INSERT OR REPLACE INTO analyst_rating "
           "(code, report_date, org_name, rating, rating_score, max_price, min_price, quarter) "
           "VALUES (?,?,?,?,?,?,?,?)")
    done = skipped = failed = 0
    t0 = time.time()
    for i, day in enumerate(todo):
        try:
            rows = fetch_day(pro, day)
            if rows:
                conn.executemany(ins, rows)
                conn.commit()
                done += 1
            else:
                skipped += 1
        except Exception as e:
            failed += 1
            es = str(e)
            if "次/天" in es:
                print(f"  ⛔ 撞每日限流(10次/天), 当日配额耗尽 → 停止(明早续跑)。done={done} @ {datetime.now():%H:%M:%S}", flush=True)
                break
            if "次/小时" in es or "频率" in es or "limit" in es.lower() or "限" in es:
                print(f"  ⚠ 撞每小时限流({es[:40]}) @ {datetime.now():%H:%M:%S}, 退避 {RATE_BACKOFF/60:.0f}min", flush=True)
                time.sleep(RATE_BACKOFF)
                continue
            if failed <= 10:
                print(f"  ✗ {day}: {type(e).__name__} {es[:80]}", flush=True)
        if done >= DAILY_LIMIT:
            print(f"  ⏸ 已达每日上限 {DAILY_LIMIT} 次, 当日停止(明早续跑) @ {datetime.now():%H:%M:%S}", flush=True)
            break
        if (i + 1) % 20 == 0:
            el = (time.time() - t0) / 60
            print(f"  进度 {i+1}/{len(todo)} done={done} skip={skipped} fail={failed} "
                  f"({el:.0f}min, 预估剩余 {(len(todo)-i-1)*MIN_INTERVAL/60:.0f}min) @ {datetime.now():%H:%M:%S}",
                  flush=True)
        time.sleep(MIN_INTERVAL)

    print(f"完成: done={done} skip={skipped} fail={failed} 耗时 {(time.time()-t0)/60:.1f}min", flush=True)
    conn.close()


if __name__ == "__main__":
    main()
