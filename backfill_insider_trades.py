"""股东增减持全宇宙回补 (tushare stk_holdertrade) — 2026-08-31。

背景: 换 alpha 类型 → 低频/事件/基本面。股东增减持(大股东/高管/产业资本真金白银买卖)
是 FinAgent 从未证伪过的新家族(区别于龙虎榜席位 = 游资/机构盘中席位)。tushare
stk_holdertrade 提供结构化 ann_date/in_de(IN增持/DE减持)/change_ratio(变动比例%)/change_vol,
全宇宙可拉(不带 ts_code 按月拉, 单月 ~760 条)。akshare 对应接口(cninfo KeyError / szse 超时 /
东财 datacenter 无此 report)不可靠, 故用 tushare。

用法:
  python backfill_insider_trades.py                       # 默认 2024-08-01 ~ 今
  python backfill_insider_trades.py --start 2024-08-01 --end 2026-08-31
"""
import sys, os, time, sqlite3, argparse
sys.path.insert(0, ".")
from datetime import date
from dateutil.relativedelta import relativedelta
from src.utils.env_boot import load_env_for

load_env_for(__file__)

# 独立库文件(非 market_data.db): web_server 常驻持有 market_data.db 写锁(卡 HF 重试),
# DDL 需独占锁会一直 "database is locked"。独立库绕开锁; 回测器 _load_qfq 用 ATTACH 读。
# 待 web_server 15:00 重启(加载 HF 离线修复)后可迁移回 market_data.db。
DB = r"<EXCLUDED_DATA_ROOT>\database\insider_trades.db"

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS insider_trades (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_code TEXT,
  code TEXT NOT NULL,
  ann_date TEXT NOT NULL,     -- 公告日期 YYYY-MM-DD (tushare 原始 YYYYMMDD 已归一)
  holder_name TEXT,           -- 股东名称
  holder_type TEXT,           -- G高管/C公司/P个人
  in_de TEXT,                 -- IN增持/DE减持
  change_vol REAL,            -- 变动数量(股)
  change_ratio REAL,          -- 变动比例(%)
  after_share REAL,
  after_ratio REAL,
  avg_price REAL,
  total_share REAL,
  created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_insider_code_date ON insider_trades(code, ann_date);
"""


def _iso(ymd) -> str:
    """tushare 'YYYYMMDD' -> 'YYYY-MM-DD' (对齐全库 YYYY-MM-DD, 见 qfq 日期格式教训)。"""
    ymd = str(ymd).strip()
    if len(ymd) == 8 and ymd.isdigit():
        return f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"
    return ymd


def _f(v):
    """float 或 None (NaN -> None)。"""
    try:
        v = float(v)
        return None if v != v else v
    except (TypeError, ValueError):
        return None


def month_ranges(start: date, end: date):
    cur = start
    # 09-02 修: 原 `cur <= end` 在 cur 恰好等于 end 时, nxt = min(cur+1月, end) = end = cur,
    # 导致 cur 永远停在 end → 死循环, 每 0.6s 撞一次 tushare(同一日重复插 28K 次 = 封禁风险)。
    # 改 `cur < end`: 最后一段 [09-01, 09-02) 正常, cur 到 end 即停, 不产生零宽 [end, end)。
    while cur < end:
        nxt = min(cur + relativedelta(months=1), end)
        yield cur, nxt
        cur = nxt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2016-01-01")  # 09-02 回补10年
    ap.add_argument("--end", default=None)
    args = ap.parse_args()

    token = os.getenv("TUSHARE_TOKEN", "")
    if not token or "your" in token:
        print("TUSHARE_TOKEN 未设置(.env)", flush=True)
        return
    import tushare as ts
    ts.set_token(token)
    pro = ts.pro_api()

    start = date.fromisoformat(args.start)
    end = date.fromisoformat(args.end) if args.end else date.today()

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")  # web_server 常驻持有写锁, 加长等待
    for attempt in range(5):
        try:
            conn.executescript(CREATE_TABLE)
            conn.commit()
            break
        except sqlite3.OperationalError as e:
            if "locked" in str(e) and attempt < 4:
                print(f"  DB locked, 重试 {attempt+1}/5 ...", flush=True)
                time.sleep(3)
            else:
                raise

    total = 0
    for s, e in month_ranges(start, end):
        s8, e8 = s.strftime("%Y%m%d"), e.strftime("%Y%m%d")
        try:
            df = pro.stk_holdertrade(start_date=s8, end_date=e8)
        except Exception as ex:
            print(f"  [{s}~{e}] 拉取失败: {ex}", flush=True)
            time.sleep(1.5)
            continue
        if df is None or len(df) == 0:
            print(f"  [{s}~{e}] 0 条", flush=True)
            time.sleep(0.5)
            continue
        # 幂等: 先清当月再插入
        conn.execute("DELETE FROM insider_trades WHERE ann_date >= ? AND ann_date < ?",
                     (s.isoformat(), e.isoformat()))
        n = 0
        for _, r in df.iterrows():
            ts_code = str(r.get("ts_code", ""))
            code = ts_code.split(".")[0].zfill(6) if ts_code else ""
            if not code:
                continue
            conn.execute(
                """INSERT INTO insider_trades
                   (ts_code, code, ann_date, holder_name, holder_type, in_de,
                    change_vol, change_ratio, after_share, after_ratio, avg_price, total_share, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (ts_code, code, _iso(r.get("ann_date", "")),
                 str(r.get("holder_name", "")) or None, str(r.get("holder_type", "")) or None,
                 str(r.get("in_de", "")) or None, _f(r.get("change_vol")), _f(r.get("change_ratio")),
                 _f(r.get("after_share")), _f(r.get("after_ratio")), _f(r.get("avg_price")),
                 _f(r.get("total_share")), time.strftime("%Y-%m-%dT%H:%M:%S")))
            n += 1
        conn.commit()
        total += n
        print(f"  [{s}~{e}] {n} 条 | 累计 {total}", flush=True)
        time.sleep(0.6)  # 限速(月度 ~25 次调用, 远低于额度)

    conn.close()
    print(f"\n完成: 共 {total} 条增减持事件", flush=True)


if __name__ == "__main__":
    main()
