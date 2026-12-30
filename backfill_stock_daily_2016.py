"""未复权日线回补 2016 → 今 (baostock adjustflag=3 不复权) — 2026-09-02。

背景: 用户指令「未复权日线分批补」。stock_daily 表现仅 1.5M 行(2025-08-13 起, 实盘采集),
缺 2016-2025 历史。前复权 qfq 已到 2016, 但未复权保留真实成交价 + amount(成交额),
是 money_flow 资金流比例的分母来源, 也是涨跌停/真实价位研究的必需。

数据源: baostock get_stock_daily(adjustflag=3 不复权), 10 年整窗不超时(实测 2.6s)。
⚠ 与 ps/pcf 回补同用 baostock —— 禁并发(天黑名单), 故本脚本 --wait-pspcf 等 ps/pcf 完成再跑。

幂等: 每股 DELETE 其全部 stock_daily 行 → INSERT 全历史(单股单事务), 重跑结果一致。
commit 每 10 只(~26s)保持短锁窗, 避免阻塞并发的 block_trades 回补(busy_timeout=60s)。

用法:
    python backfill_stock_daily_2016.py --limit 20      # 试跑 20 只
    python backfill_stock_daily_2016.py --resume        # 全量续跑(跳过已覆盖)
"""
import argparse
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta

sys.path.insert(0, ".")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2016-01-01"


def init_table():
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=300000")
    # 幂等建表(表已存在则跳过)
    conn.commit()
    conn.close()


def _norm_date(d) -> str:
    if d is None:
        return ""
    d = str(d)
    if len(d) == 8 and d.isdigit():
        return f"{d[:4]}-{d[4:6]}-{d[6:]}"
    return d


# ── 域切分（2026-10-08 加）—— ⛔ 只改【读数】，⛔ 不改宇宙 ─────────────────────
# 背景：用户看到 `失败 1006` 以为「A 股缺了 1006 只」。实测下来这个 1006 是【混计数】：
# 宇宙 8194 = A 股 5469 + 基金/ETF 2716 + 北交所 9（那 9 只被 stocks 表【误标】market='SH'，名字带 N）。
# ⚠⚠ 曾经打算「把基金排除出宇宙」——量过之后【否决】，因为那会静默拆掉一条活路：
#   baostock 服务基金，但窗口只从 2026-01-05 起（A 股从 2016-01-04 起）；
#   基金段 1947 只有行，其中【1252 只只由本 job 覆盖】，而 ETF job 最后一笔停在 2026-09-04。
#   ⇒ 排除基金 = 拆掉这 1252 只唯一的覆盖路径，⛔ 且无任何告警（准则 15）。
# 所以本笔只把 `失败` 这个混计数【按域拆开】，并另报「域内零行数」。
SH_STOCK3 = ("600", "601", "603", "605", "688", "689")          # 沪主板 + 科创
SZ_STOCK3 = ("000", "001", "002", "003", "300", "301", "302")   # 深主板/中小 + 创业板
# 基金/ETF/LOF：复用本仓【已有】权威口径（backfill_etf_daily_2016.py:63 逐字「ETF 域只有 5(沪)/1(深)」），
# ⛔ 不另造一把尺子。
FUND_PREFIX1 = ("1", "5")
SEGMENTS = ("A股", "基金", "其他")
# 各段【下界】（2026-10-08 实测 A股 5469 / 基金 2716 / 其他 9）。⛔ 不是精确值，是「某段塌了 ⇒
# `seg_of()` 的分类坏了」的阈值。
# ⚠⚠ 为什么不用「三桶之和 == 宇宙」当判据：那是【构造上恒真】的（`by` 就是按 `seg_of()` 的返回
#   值累加的 ⇒ 无论怎么分类，和都等于宇宙）⇒ 它塞坏样本照样绿（2026-10-08 实测，见
#   `logs/tmp/_due1008/_probe_seg_and_zero.py` 第 3 组）。准则 06：判据必须能在某个输入下为假。
SEG_FLOOR = {"A股": 5000, "基金": 2000, "其他": 1}


def seg_of(code: str) -> str:
    """代码 → 段名。⚠ 调用方不得假设「三桶之和 == 宇宙」是判据 —— 那是构造上恒真的；
    真正的自证在 `report_zero_rows()` 里（每段下界 `SEG_FLOOR`）。"""
    if code[:3] in SH_STOCK3 + SZ_STOCK3:
        return "A股"
    if code[:1] in FUND_PREFIX1:
        return "基金"
    return "其他"


def get_universe() -> list[dict]:
    conn = sqlite3.connect(DB, timeout=30)
    today = date.today().isoformat()
    rows = conn.execute(
        """
        SELECT code, list_date, delist_date
        FROM stocks
        WHERE market IN ('SH','SZ')
          AND (COALESCE(list_date,'')='' OR list_date <= ?)
          AND (COALESCE(delist_date,'')='' OR delist_date >= ?)
        ORDER BY code
        """,
        (today, SINCE),
    ).fetchall()
    conn.close()
    return [{"code": c, "list": _norm_date(l), "delist": _norm_date(d)} for c, l, d in rows]


def intended_start(sym: dict) -> str:
    lst = sym["list"]
    if lst and lst > SINCE:
        return lst
    return SINCE


def already_covered(sym: dict, conn: sqlite3.Connection) -> bool:
    start = intended_start(sym)
    mn = conn.execute("SELECT MIN(date) FROM stock_daily WHERE code=?", (sym["code"],)).fetchone()[0]
    if mn is None:
        return False
    threshold = (datetime.strptime(start, "%Y-%m-%d") + timedelta(days=60)).strftime("%Y-%m-%d")
    return mn <= threshold


def wait_pspcf():
    """等 ps/pcf 回补(b6dtsab4y)完成 —— baostock 禁并发 + market_data.db 写锁。"""
    print("等待 ps/pcf 回补完成(baostock 禁并发 + DB 锁)...", flush=True)
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    last = conn.execute("SELECT COUNT(*) FROM valuation_baostock_hist").fetchone()[0]
    stall = 0
    while True:
        time.sleep(300)
        cur = conn.execute("SELECT COUNT(*) FROM valuation_baostock_hist").fetchone()[0]
        if cur == last:
            stall += 1
            if stall >= 3:
                break
        else:
            stall = 0
        print(f"  ps/pcf 进度 {cur:,} 行", flush=True)
        last = cur
    conn.close()
    print("ps/pcf 完成, 开始未复权日线回补", flush=True)


def report_zero_rows(conn: sqlite3.Connection) -> dict:
    """⭐ 重锚后的失败口径（2026-10-08 用户点名）= 「域内零行数」，分母与分子【同时】打出。

    ⚠⚠ 它是【时点量】，⛔ 不是本轮的失败数：`--limit` / `--resume` 下它量的是【跑完之后
      `stock_daily` 里的状态】，与本次抓取了几只无关 ⇒ ⛔ 别写成「本轮失败 N 只」。
    ⚠ 阈值 ⛔ 不写死：域由 `get_universe()` 定，口径改了这里跟着变。
    """
    universe = get_universe()
    have = {r[0] for r in conn.execute("SELECT DISTINCT code FROM stock_daily")}
    by = {seg: [0, 0] for seg in SEGMENTS}          # [零行, 分母]
    for sym in universe:
        seg = seg_of(sym["code"])
        by[seg][1] += 1
        if sym["code"] not in have:
            by[seg][0] += 1

    # 自证：每段必须够大。某段塌到下界以下 ⇒ `seg_of()` 的分类坏了 ⇒ ⛔ 下面的段名不可信，
    # 而【报出来的数会是错的】⇒ 宁可不报也不报假（准则 10 / 06）。
    bad = [f"{seg} 只有 {by[seg][1]} 只 (< {SEG_FLOOR[seg]})"
           for seg in SEGMENTS if by[seg][1] < SEG_FLOOR[seg]]
    if bad:
        raise RuntimeError(
            "域切分疑似坏了: " + " · ".join(bad)
            + " ⇒ `seg_of()` 的前缀表过期或分类塌了，⛔ 别拿段名当结论")
    print(f"\n⭐ 域内零行数（时点量 {date.today().isoformat()}）—— 失败口径重锚：", flush=True)
    for seg in SEGMENTS:
        z, t = by[seg]
        print(f"   {seg:<3} 零行 {z:>5} / {t:>5} 只", flush=True)
    return {seg: by[seg][0] for seg in SEGMENTS}


def run(limit: int = None, resume: bool = False, sleep_s: float = 0.15) -> dict:
    from src.data.sources.baostock_client import get_stock_daily

    universe = get_universe()
    end = date.today().isoformat()
    print(f"宇宙 {len(universe)} 只, 窗口 {SINCE}~{end}", flush=True)

    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=300000")
    stored = skipped = 0
    # ⭐ 失败按【域】拆开（2026-10-08 用户点名）—— 旧的单个 `失败` 把基金/北交所的失败
    # 与 A 股失败混成一个数，于是「A 股缺了 1006 只」是个假读法（A 股段实测零行 = 0）。
    failed = {seg: 0 for seg in SEGMENTS}
    n = len(universe) if limit is None else min(limit, len(universe))

    t0 = time.time()
    for i, sym in enumerate(universe[:n]):
        seg = seg_of(sym["code"])
        if resume and already_covered(sym, conn):
            skipped += 1
            continue
        try:
            df = get_stock_daily(sym["code"], SINCE, end)
            if df is None or len(df) == 0:
                failed[seg] += 1
            else:
                # 原 DELETE-then-INSERT: baostock 滞后 T+1, 重跑会先删掉每日管线已采的最新日
                # 再插回旧快照 → 最新 bar 永久丢失(crash 在 DELETE/INSERT 间更会整段丢)。
                # 改 INSERT OR REPLACE(PRIMARY KEY code,date 幂等), 不删 → 最新日不被触碰。
                rows = []
                for _, r in df.iterrows():
                    d = str(r["date"])
                    iso = f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 else d
                    rows.append((sym["code"], iso, r["open"], r["high"], r["low"], r["close"],
                                 r["pre_close"], r["volume"], r["amount"],
                                 r["turnover"], r["change_pct"]))
                conn.executemany(
                    """INSERT OR REPLACE INTO stock_daily
                       (code, date, open, high, low, close, pre_close, volume, amount, turnover, change_pct)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)""", rows)
                stored += len(rows)
                conn.commit()   # 每只 commit: 写锁只持 ~ms, 不阻塞每日采集(09-02 占锁教训)
        except Exception as e:
            conn.rollback()     # 异常回滚, 释放写锁
            print(f"  {sym['code']}: 异常 {e}", flush=True)
            failed[seg] += 1

        if (i + 1) % 10 == 0:
            el = time.time() - t0
            rate = el / (i + 1)
            eta = rate * (n - i - 1)
            print(f"  [{i+1}/{n}] 累计 {stored} 行 / 失败  A股 {failed['A股']}"
                  f" · 基金 {failed['基金']} · 其他 {failed['其他']} / 跳过 {skipped} "
                  f"| 单只 {rate:.1f}s ETA {eta/60:.0f}min", flush=True)
        time.sleep(sleep_s)

    conn.commit()
    zero_rows = report_zero_rows(conn)      # ⭐ 重锚的失败口径（时点量，见其 docstring）
    conn.close()
    el = time.time() - t0
    print(f"\n完成: {stored} 行 / 失败  A股 {failed['A股']} · 基金 {failed['基金']}"
          f" · 其他 {failed['其他']} / 跳过 {skipped} (共 {n} 只, 耗时 {el/60:.0f}min)", flush=True)
    return {"stored": stored, "failed": failed, "skipped": skipped, "zero_rows": zero_rows}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="未复权日线历史回补 2016")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--no-wait", action="store_true", help="不等 ps/pcf")
    args = p.parse_args()
    if not args.no_wait:
        wait_pspcf()
    run(limit=args.limit, resume=args.resume)
