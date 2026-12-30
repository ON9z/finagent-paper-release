"""5分钟线历史回补 2016 → 今 (tushare stk_mins, 不复权真实价) — 2026-09-02。

背景: 用户指令「历史分钟数据源, tushare 找一下」→ 已证实 tushare stk_mins 有 2009 起的
历史分钟线(baostock 5min 只回 ~半年, akshare/东财分钟线历史很浅)。全宇宙回补。

⚠️ 权限(核心前提): stk_mins 是「单独付费权限」(2000元/年), 不在积分范畴。
  - 未开通: 1次/小时(实测报错「频率超限(1次/小时)」) → 全宇宙 12 年, 不可行。
  - 开通后: 500次/分钟, 每次 8000 行, 历史 2009 起 → 全宇宙 ~6 小时。
  本脚本默认按付费档设计(--sleep 0.2 = 300/min, 留 60% 余量), 未开通时 --test 会报频率超限。

数据源: pro.stk_mins(ts_code, freq='5min', start_date, end_date), 不复权。
  单次上限 8000 行, 5min ≈ 49 bar/日 → CHUNK_DAYS=150 交易日(≈7350 行)留安全边。
落库: minute_bars.db 的 minute_bars_5m 表 (code, ts, open, high, low, close, vol, amount)。
语义: 不复权真实成交价, vol=手 amount=元, 每根增量 —— 与 live 采集 minute_bars 同口径
  (对比 baostock minute_bars_hist 是前复权, 勿混)。

⚠️ 与 live 分钟采集并发: minute_bars.db 同文件(表不同), 写锁是文件级。已开 WAL + 每 20 块
commit(≈4s 短锁窗) + busy_timeout 30s, 避免阻塞实盘 minute_collector。建议收盘后启动更稳。

⚠️ 独立写 minute_bars.db(非 market_data.db), 与 ps/pcf、block_trades 等回补无锁冲突,
tushare 与 baostock 是不同源, 可并行跑。

成本: 全宇宙 ~5840 只 × 平均 ~12 块 ≈ 7 万次 ÷ 300/min ≈ 4 小时(视上市年份浮动)。
存储: 全宇宙 ≈ 4.5 亿 bar ≈ 40-50 GB(D: 现有 519G 空闲, 够)。

用法:
    python backfill_minute_tushare.py --test 600519        # 单块试跑: 验证权限+列名+样本
    python backfill_minute_tushare.py --limit 20           # 试跑前 20 只
    python backfill_minute_tushare.py --resume             # 全量续跑(推荐, 断点续跑)
    python backfill_minute_tushare.py --stats              # 看覆盖率
"""
import argparse
import sqlite3
import sys
import time
from datetime import date, datetime

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MINUTE_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = date(2016, 1, 4)
FREQ = "5min"
CHUNK_DAYS = 150       # 交易日/块: 150 × ~49 bar = 7350 < 8000 单次上限
COMMIT_EVERY = 20      # 每 N 块 commit(≈4s 短锁窗, 减少与 live 采集的写锁竞争)


def _token() -> str:
    for line in open(".env", encoding="utf-8"):
        if line.startswith("TUSHARE_TOKEN"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("TUSHARE_TOKEN 未在 .env 中找到")


def _pro():
    import tushare as ts
    ts.set_token(_token())
    return ts.pro_api()


def _ts_code(code: str) -> str:
    c = code[0]
    if c == "6":
        return code + ".SH"
    if c in "03":
        return code + ".SZ"
    if c == "9":
        return code + ".SH"   # B股沪
    if c == "2":
        return code + ".SZ"   # B股深
    return code + ".BJ"       # 北交所(应已被 universe 过滤掉)


def _norm_date(d) -> date | None:
    if d is None:
        return None
    d = str(d)
    if len(d) == 8 and d.isdigit():
        d = f"{d[:4]}-{d[4:6]}-{d[6:]}"
    try:
        return date.fromisoformat(d[:10])
    except ValueError:
        return None


def init_tables():
    conn = sqlite3.connect(MINUTE_DB, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")          # 允许 live 采集并发读
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS minute_bars_5m (
            code TEXT, ts TEXT, open REAL, high REAL, low REAL, close REAL,
            vol REAL, amount REAL, PRIMARY KEY (code, ts)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mb5m_code ON minute_bars_5m(code)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS _tushare_min5_progress (
            code TEXT PRIMARY KEY, last_date TEXT, updated_at TEXT
        )
    """)
    conn.commit()
    conn.close()
    print("表 minute_bars_5m / _tushare_min5_progress 已就绪 (WAL)", flush=True)


def trading_days() -> list[date]:
    from src.utils.calendar import get_calendar
    cal = get_calendar()
    return sorted(d for d in cal._trading_dates if SINCE <= d <= date.today())


def get_universe() -> list[dict]:
    """SH+SZ 全部(含退市), 当前在册(delist 空)优先。"""
    conn = sqlite3.connect(MARKET_DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    rows = conn.execute(
        """
        SELECT code, list_date, delist_date FROM stocks
        WHERE market IN ('SH','SZ')
        ORDER BY (delist_date IS NULL OR delist_date='') DESC, code
        """
    ).fetchall()
    conn.close()
    return [{"code": c, "list": _norm_date(l), "delist": _norm_date(d)} for c, l, d in rows]


def stock_window(sym: dict, days: list[date]) -> list[date]:
    start = max(sym["list"] or SINCE, SINCE)
    end = min(sym["delist"] or date.today(), date.today())
    return [d for d in days if start <= d <= end]


def chunk_days(days: list[date], size: int = CHUNK_DAYS) -> list[list[date]]:
    return [days[i:i + size] for i in range(0, len(days), size)]


def fetch_chunk(pro, ts_code: str, start: date, end: date):
    s = f"{start.isoformat()} 09:00:00"
    e = f"{end.isoformat()} 16:00:00"
    for attempt in range(5):
        try:
            return pro.stk_mins(ts_code=ts_code, freq=FREQ, start_date=s, end_date=e)
        except Exception as ex:
            msg = str(ex)
            # 未开通权限 = 1次/小时; 开通后 = 500次/分钟, 限频罕见。退避等足窗口。
            is_rate = any(k in msg for k in ("频率", "每分钟", "每小时", "访问", "权限", "限", "积分"))
            wait = (70 if "小时" in msg else 15) * (attempt + 1) if is_rate else 3 * (attempt + 1)
            print(f"    [{ts_code}] 重试{attempt + 1}: {msg[:60]} (等 {wait}s)", flush=True)
            time.sleep(wait)
    return None


def store(conn, code: str, df) -> int:
    if df is None or len(df) == 0:
        return 0
    rows = []
    for r in df.itertuples():
        try:
            rows.append((code, str(r.trade_time), float(r.open), float(r.high),
                         float(r.low), float(r.close), float(r.vol), float(r.amount)))
        except Exception:
            continue
    if rows:
        conn.executemany(
            "INSERT OR REPLACE INTO minute_bars_5m VALUES (?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def test(code: str):
    pro = _pro()
    days = trading_days()
    sym = {"code": code, "list": None, "delist": None}
    win = stock_window(sym, days)
    chunks = chunk_days(win)
    print(f"{code} 交易日窗口 {len(win)} 天, 共 {len(chunks)} 块", flush=True)
    c = chunks[0]
    df = fetch_chunk(pro, _ts_code(code), c[0], c[-1])
    if df is None:
        print("返回 None(可能仍未开通权限或限频)", flush=True)
        return
    print(f"首块 {c[0]}~{c[-1]}: {len(df)} 行, 列 {list(df.columns)}", flush=True)
    print(df.head(3).to_string(), flush=True)
    print(df.tail(2).to_string(), flush=True)


def run(limit: int = None, resume: bool = False, sleep_s: float = 0.2) -> dict:
    pro = _pro()
    days = trading_days()
    universe = get_universe()
    if limit:
        universe = universe[:limit]

    # 预计算总块数(精确 ETA)
    chunks_per = {}
    total_chunks = 0
    for sym in universe:
        nc = len(chunk_days(stock_window(sym, days)))
        chunks_per[sym["code"]] = nc
        total_chunks += nc

    print(f"宇宙 {len(universe)} 只, 交易日 {len(days)} 天 ({days[0]}~{days[-1]}), "
          f"总 {total_chunks} 块, {CHUNK_DAYS} 日/块, {sleep_s}s/次(~{60/max(sleep_s,0.01):.0f}/min)",
          flush=True)

    conn = sqlite3.connect(MINUTE_DB, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    done = {r[0]: r[1] for r in conn.execute(
        "SELECT code, last_date FROM _tushare_min5_progress").fetchall()}

    total_bars = done_chunks = fail = fetched = 0
    t0 = time.time()

    for i, sym in enumerate(universe):
        code = sym["code"]
        win = stock_window(sym, days)
        if not win:
            continue
        last = done.get(code)
        for c in chunk_days(win):
            if last and c[-1] <= date.fromisoformat(last):
                done_chunks += 1
                continue
            df = fetch_chunk(pro, _ts_code(code), c[0], c[-1])
            if df is None:
                fail += 1
                break   # 本股中断(缺口在尾部), 续跑从该块重试
            total_bars += store(conn, code, df)
            fetched += 1
            conn.execute(
                "INSERT OR REPLACE INTO _tushare_min5_progress VALUES (?,?,?)",
                (code, c[-1].isoformat(), datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            if fetched % COMMIT_EVERY == 0:
                conn.commit()
            time.sleep(sleep_s)

        if (i + 1) % 50 == 0 or i + 1 == len(universe):
            el = time.time() - t0
            processed = sum(chunks_per.get(u["code"], 0) for u in universe[:i + 1])
            rate_min = processed / max(el, 1) * 60
            remain = total_chunks - processed
            print(f"  [{i+1}/{len(universe)}] {code}: 累计 {total_bars:,} bar / "
                  f"失败 {fail} | {rate_min:.0f} 块/min ETA {remain/max(rate_min,1):.0f}min",
                  flush=True)

    conn.commit()
    conn.close()
    el = time.time() - t0
    print(f"\n完成: {total_bars:,} bar / 失败 {fail} 块 (共 {len(universe)} 只, "
          f"耗时 {el/60:.0f}min)", flush=True)
    return {"bars": total_bars, "fail": fail}


def stats():
    conn = sqlite3.connect(MINUTE_DB, timeout=30)
    r = conn.execute("SELECT COUNT(*), COUNT(DISTINCT code) FROM minute_bars_5m").fetchone()
    p = conn.execute("SELECT COUNT(*) FROM _tushare_min5_progress").fetchone()[0]
    conn.close()
    print(f"minute_bars_5m: {r[0]:,} 行 / {r[1]} 只; 进度表 {p} 只", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Tushare 5分钟线历史回补 2016 (付费档)")
    p.add_argument("--test", type=str, default=None, help="单块试跑某只, 验证权限+列名+样本")
    p.add_argument("--limit", type=int, default=None, help="只补前 N 只")
    p.add_argument("--resume", action="store_true", help="续跑(跳过已完成 chunk)")
    p.add_argument("--sleep", type=float, default=0.2, help="每块间隔秒(默认 0.2 ≈ 300/min)")
    p.add_argument("--stats", action="store_true")
    args = p.parse_args()

    init_tables()
    if args.stats:
        stats()
    elif args.test:
        test(args.test)
    else:
        run(limit=args.limit, resume=args.resume, sleep_s=args.sleep)
        stats()
