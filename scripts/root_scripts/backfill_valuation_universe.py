"""全宇宙估值历史回补 10 年 (baostock 不复权) — 2026-09-02。

背景: 用户指令「所有数据回补10年」, ps/pcf 是 6 域里唯一未扩的估值域。value(PE/PB/PS/PCF)
因子虽已证伪(小市值马甲, 见 finagent-size-value-validation), 但为数据完备性 + 未来研究
无幸存者偏差, 用户拍板「要」。baostock query_history_k_data_plus(adjustflag=3 不复权)
10 年整窗不超时(实测 2.62s; 4 年超时 10002007 是前复权 qfq 特有), 故每股 1 次查询, 无需分块。

宇宙 = stocks 表(SH+SZ, 排除北交所 .BJ —— baostock 不覆盖 BSE), 幸存者修正后
(list_date/delist_date 齐全, 见 backfill_qfq_universe.py 的 update_stocks_metadata)。
退市票 baostock 可能无数据 → 记 failed(不影响继续)。

成本: ~7100 只 × 2.6s ≈ 5 小时, 串行 + 0.15s 间隔。可续跑 --resume(跳过已回补早期数据的股票,
单股数据是单次 executemany 原子插入, 故「有早期数据 = 已完成」判定可靠)。

用法:
    python backfill_valuation_universe.py --limit 20      # 试跑 20 只
    python backfill_valuation_universe.py --resume        # 全量续跑
"""

import argparse
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta

sys.path.insert(0, ".")

# ⭐ 2026-09-30（账本 `A51` 的残端）：**「无数据/空表」那一支的按类去重集合**。
#   ⚠ 为什么需要：那一支原来**完全静默**，而它正是「`failed` 涨、日志里 `异常` 0 命中」的来源
#     （⭐ `baostock_client` 内部吞掉异常后 `return` 空 DataFrame ⇒ 不走本层的 `except`）。
#   ⭐ 按【板块前缀】去重（⛔ 不按整只 —— 150 只失败不该打 150 行）；
#     ⚠ 前缀正是当年「沪市那批全失败」能被一眼看出来的那个粒度 ✓
_NODATA_SEEN: set = set()


def note_nodata(code: str) -> str | None:
    """⭐ **纯函数**（⚠ 为了能被已知坏样本喂靶 —— 本仓既有的那条形状）。

    ⚠ 返回**该板块前缀第一次**出现「无数据」时要打的**那一行**；同类后续返回 `None`（⛔ 不刷屏）。
    ⭐ 判据（可复跑）：`note_nodata("600000")` 首次非 None、**第二次 None**；
       另一个前缀（`note_nodata("000001")`）**仍非 None** ✓
    """
    key = code[:2] + "**"
    if key in _NODATA_SEEN:
        return None
    _NODATA_SEEN.add(key)
    return (f"  {code}: 无数据/空表（⛔ 非异常 —— client 内部已吞并返空）"
            f"（本前缀 {key} 首次，同类后续不再逐条打印）")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2016-01-01"   # 回补起点(用户指令「回补10年」)


def init_table():
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS valuation_baostock_hist (
            symbol TEXT, date TEXT, close REAL,
            pe_ttm REAL, pb REAL, ps_ttm REAL, pcf_ncf REAL, is_st INTEGER,
            PRIMARY KEY (symbol, date)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_vbh_date ON valuation_baostock_hist(date)")
    conn.commit()
    conn.close()


def _norm_date(d) -> str:
    """list_date/delist_date 归一化: NULL→'' / int(YYYYMMDD)→'YYYY-MM-DD' / text 原样。

    实测 stocks 表混三种类型: 536 int(15xxxx ETF 的 list_date=20260820)、1212 null、5892 text。
    """
    if d is None:
        return ""
    d = str(d)
    if len(d) == 8 and d.isdigit():
        return f"{d[:4]}-{d[4:6]}-{d[6:]}"
    return d


def get_universe() -> list[dict]:
    """全宇宙 A 股(SH+SZ, 排除北交所), 2016 窗口内有交易日的票, 返回 [{code,list,delist}]。"""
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
    """该股回补起点 = max(SINCE, list_date)。"""
    lst = sym["list"]
    if lst and lst > SINCE:
        return lst
    return SINCE


def already_covered(sym: dict, conn: sqlite3.Connection) -> bool:
    """有「起点附近」的数据 = 已回补(单股单次原子插入)。起点 +60 天留余量。"""
    start = intended_start(sym)
    mn = conn.execute(
        "SELECT MIN(date) FROM valuation_baostock_hist WHERE symbol=?", (sym["code"],)
    ).fetchone()[0]
    if mn is None:
        return False
    threshold = (datetime.strptime(start, "%Y-%m-%d") + timedelta(days=60)).strftime("%Y-%m-%d")
    return mn <= threshold


def run(limit: int = None, resume: bool = False, sleep_s: float = 0.15) -> dict:
    from src.data.sources.baostock_client import get_valuation_history

    init_table()
    universe = get_universe()
    end = date.today().isoformat()
    print(f"宇宙 {len(universe)} 只, 窗口 {SINCE}~{end} (每股 1 次查询)", flush=True)

    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=30000")
    stored = failed = skipped = 0
    n = len(universe) if limit is None else min(limit, len(universe))

    t0 = time.time()
    for i, sym in enumerate(universe[:n]):
        if resume and already_covered(sym, conn):
            skipped += 1
            continue
        try:
            df = get_valuation_history(sym["code"], SINCE, end)
            if df is None or len(df) == 0:
                # ⭐⭐ 2026-09-30（账本 `A51` 的残端）：**这一支原来是【完全静默】的** ——
                #   ⚠ 而它正是那条「`failed` 在涨、而日志里 grep `异常` = **0 命中**」的来源。
                #   ⭐ 机制（读码，⛔ 非推断）：`baostock_client.get_valuation_history` 在内部
                #     **吞掉异常并 `return` 空 DataFrame**（其 docstring 逐字「失败/无数据返回空 DataFrame」）
                #     ⇒ 走到**这一支**，**⛔ 不走下面那个 `except`**（那只接「异常传到本层」的情况）
                #     ⇒ ⭐ 于是「无数据」和「异常被吞」在日志里**都表现为失败 + 0 行输出** ✓
                #   ⇒ 本笔给它一条输出，**按原因去重**（⚠ 150 只失败不该打 150 行 ——
                #     照 `b0f0d7d` 在 `baostock_client` 立的那条形状：**首次或按类去重**）✓
                #   ⭐ 判据（可复跑）：跑一次后，日志里**能区分**「失败是【无数据】还是【异常】」——
                #     前者由本行给出（每类一次），后者由下面 `except` 的 `异常 {e}` 给出 ✓
                _msg = note_nodata(sym["code"])
                if _msg:
                    print(_msg, flush=True)
                failed += 1
            else:
                rows = []
                for _, r in df.iterrows():
                    d = str(r["date"])
                    if len(d) != 8:
                        continue
                    iso = f"{d[:4]}-{d[4:6]}-{d[6:]}"
                    rows.append((sym["code"], iso, r["close"], r["pe_ttm"], r["pb"],
                                 r["ps_ttm"], r["pcf_ncf"], int(r["is_st"])))
                conn.executemany(
                    """INSERT OR REPLACE INTO valuation_baostock_hist
                       (symbol, date, close, pe_ttm, pb, ps_ttm, pcf_ncf, is_st)
                       VALUES (?,?,?,?,?,?,?,?)""", rows)
                stored += len(rows)
                conn.commit()   # 每只 commit: 写锁只持 ~ms, 不阻塞每日采集(09-02 占锁 200s/批 教训)
        except Exception as e:
            conn.rollback()     # 异常回滚, 释放写锁
            print(f"  {sym['code']}: 异常 {e}", flush=True)
            failed += 1

        if (i + 1) % 50 == 0:
            el = time.time() - t0
            rate = el / (i + 1)
            eta = rate * (n - i - 1)
            print(f"  [{i+1}/{n}] 累计 {stored} 行 / 失败 {failed} / 跳过 {skipped} "
                  f"| 单只 {rate:.1f}s ETA {eta/60:.0f}min", flush=True)
        time.sleep(sleep_s)

    conn.commit()
    conn.close()
    el = time.time() - t0
    print(f"\n完成: {stored} 行 / 失败 {failed} / 跳过 {skipped} (共 {n} 只, 耗时 {el/60:.0f}min)",
          flush=True)
    return {"stored": stored, "failed": failed, "skipped": skipped}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="全宇宙估值历史回补 10 年")
    p.add_argument("--limit", type=int, default=None, help="只跑前 N 只(试跑)")
    p.add_argument("--resume", action="store_true", help="跳过已回补早期数据的股票")
    args = p.parse_args()
    run(limit=args.limit, resume=args.resume)
