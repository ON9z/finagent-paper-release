#!/usr/bin/env python
"""回补市值/估值: tushare daily_basic → stock_daily_qfq(total_mv/circ_mv/pe_ttm/pb) + stocks(total_shares/float_shares)。

为什么: stocks.total_shares/float_shares 全 NULL, stock_daily/stock_daily_qfq 的 total_mv/circ_mv/pe_ttm/pb
全 NULL(整个估值块从没填充, 同 is_st 列的静默缺口)。size 因子(小市值=唯一双 regime 稳健, 见
finagent-pandaai-size-dominates)和 value 因子(5年唯一活口, 见 finagent-pandaai-5yr-value-only)
都卡在这——没有市值/估值就无从算 size/value。

⚠ 目标表是 stock_daily_qfq(前复权, 4年, 回测器 _load_qfq 的源), 不是 stock_daily(非复权仅1年)。
total_mv 是「该交易日实际市值」, 与价格是否复权无关, 故可直接并进 qfq 表按 (code,date) 存。

数据源: tushare daily_basic(单日全市场 ~5000 股, 一调用, 已实测 2022-07-21 起可用)。单位:
  - total_mv / circ_mv   = 万元(市值)
  - total_share / float_share = 万股(股本)
  - pe_ttm / pb          = 无量纲
  - 已核对 600519@20260828: total_mv=162185586.784万(=1.62万亿), total_share=125008.16万股(=12.5亿股) ✓

点-in-time 铁律: total_mv/circ_mv/pe_ttm/pb 都是「该交易日收盘」快照, 无未来函数; 信号日 t 用 t 日
收盘市值, t+1 开盘买入(与龙虎榜/财报 shift(1) 同口径)。

窗口: 2022-07-21(qfq 数据起点) ~ 最新交易日, 最大化 size/value 因子回测长度。
断点续跑: 某日 stock_daily_qfq 已有 total_mv 则跳过。节流 ~0.3s/日; 命中 tushare 限流退避 60s。

用法:
  python scripts/backfill_market_cap.py                    # 全量续跑
  python scripts/backfill_market_cap.py --limit 5          # 冒烟/分片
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
DEFAULT_START = "2022-07-21"     # qfq 数据起点(见 backfill_qfq 4年回补)
MIN_INTERVAL = 0.3               # 秒/交易日, 远低于 tushare 限流
# ── 估值覆盖率达标线（09-19 新增, **实测校准, 分两个时代**）─────────────────
# 背景: 原 `already_done` 是 `n > 0`（有 1 行非空就判整天完成）⇒ 缺口永久固化。
#
# ★ 实测（09-19 11:30，全历史 2,604 个交易日的 total_mv 覆盖率按月）:
#     2016-01 ~ 2022-06  ≈ 98%
#     2023-01 ~ 2025-12  **100.00%**（整整 3 年，一天不差）
#     2026-01            79.60%   ← ★ 断崖
#     2026-09            75.92%   ← 之后逐月缓降
#   ⇒ **源头在 2026-01 变了**。**已验证不可补**: 强制重取 09-18（`done=1`，真调了
#     tushare）后仍是 5,209/6,879 = **75.72%，一行没多** ⇒ 是 tushare 侧的真实上限,
#     不是本地缺口。
#
# ⇒ **单一阈值必然错一半**: 0.997 会让 2026 全部 ~180 个交易日**每天重试**;
#   而一个低阈值(如 0.72)则对 2023–2025 的 100% 完全无感。故**分段**。
# ── 「该日估值是否补足」的正确模型（09-19 11:38 —— 由用户一句质疑逼出来的）──
#
# ⚠ 我最初把它当成「**源头退化**」，还据此造了三个时代的硬编码阈值。**那条诊断全错。**
#
# ★ 真因：**分母里混进了本来就不该有估值的码。**
#   实测（09-19 11:36）:
#     · 09-18 的 1,670 个 `total_mv IS NULL`，**前缀 100% 是 15/51/52/53/55/56/58 = ETF/LOF**
#       （市值对 ETF 无意义, tushare `daily_basic` 也不返回）
#     · 2016–2022 的 NULL 里另有 **92xxxx = 北交所**（tushare 同样不覆盖）
#     · 这 1,670 个码在 **2024/2025 的日期里存在数量 = 0** ⇒ **2026 起宇宙才装进 ETF**
#       ⇒ 所谓「2026-01 断崖」不是退化, 是**宇宙扩了**
#
# ★ 排除 [ETF + 北交所] 后，**全历史 2,604 个交易日最差 = 99.88%**（2016-03~04），
#   2023 起全部 **100.00%** ⇒ **一个阈值就够，不需要分时代**。
#   ⇒ 用户最初提的 **0.997** 直接成立。
EXCLUDE_NON_VALUED = ("substr(code,1,2) IN ('15','51','52','53','55','56','58') "
                      "OR substr(code,1,2)='92'")
COVERAGE_MIN = 0.997             # 该日「本该有估值」的码里, 有多少真的拿到了


RATE_BACKOFF = 60.0

DAILY_FIELDS = "ts_code,total_mv,circ_mv,pe_ttm,pb,total_share,float_share"
# stock_daily_qfq 需新增的估值列(ALTER TABLE 幂等)
VALUATION_COLS = ["total_mv", "circ_mv", "pe_ttm", "pb"]


# ⚠ 2026-10-08：原来是裸 open(".env") —— ⛔ cwd 相关（cwd≠仓根时抛「未在 .env 找到」，
#   现象像「token 没配」而不是「路径没找对」）。⇒ 锚定【项目根】（口径 `A-5e` D）。
_ENV_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")


def _load_token() -> str:
    for line in open(_ENV_FILE, encoding="utf-8"):
        if line.startswith("TUSHARE_TOKEN="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("TUSHARE_TOKEN 未在 .env 找到")


def _map_code(ts_code: str) -> str:
    """'000001.SZ' → '000001'(6位, 对齐 stock_daily_qfq.code / stocks.code)。"""
    return ts_code.split(".")[0]


def trading_days(pro, start: str, end: str) -> list[str]:
    """tushare 交易日历 → ['YYYY-MM-DD', ...]。start/end 传 'YYYYMMDD'。"""
    df = pro.trade_cal(exchange="SSE", start_date=start, end_date=end, is_open="1")
    days = sorted(str(d) for d in df["cal_date"].tolist())
    return [f"{d[:4]}-{d[4:6]}-{d[6:]}" for d in days]


def _f(v):
    try:
        f = float(v)
        return None if f != f else f   # NaN → None
    except (TypeError, ValueError):
        return None


def fetch_day(pro, day: str) -> list[tuple]:
    """拉某交易日全市场估值 → [(code, total_mv, circ_mv, pe_ttm, pb, total_share, float_share)]。
    total_mv/circ_mv=万元, total_share/float_share=万股(tushare 原生单位)。"""
    td = day.replace("-", "")
    df = pro.daily_basic(trade_date=td, fields=DAILY_FIELDS)
    if df is None or df.empty:
        return []
    return [(_map_code(str(r["ts_code"])), _f(r.get("total_mv")), _f(r.get("circ_mv")),
             _f(r.get("pe_ttm")), _f(r.get("pb")),
             _f(r.get("total_share")), _f(r.get("float_share")))
            for _, r in df.iterrows()]


def ensure_cols(conn: sqlite3.Connection):
    existing = {r[1] for r in conn.execute("PRAGMA table_info(stock_daily_qfq)").fetchall()}
    for col in VALUATION_COLS:
        if col not in existing:
            conn.execute(f"ALTER TABLE stock_daily_qfq ADD COLUMN {col} REAL")
    conn.commit()


PROGRESS_TABLE = "_market_cap_progress"


def ensure_progress_table(conn: sqlite3.Connection) -> None:
    """建进度表并**一次性 bootstrap 播种**（#178）。

    ★ 为什么要进度表，而不是继续从数据反推覆盖率（09-19 11:5x #178）：
      实测 tushare `daily_basic` 09-18 返回 **5,553** 条，而本地该日 `total_mv` 非空 **5,209** ——
      差 **344**（这些码不在 `stock_daily_qfq` 里，`UPDATE ... WHERE code=? AND date=?` 碰不到它们）
      ⇒ **「本地非空数 ≥ 源头行数」永远不成立** ⇒ 会无限重试。
      ⇒ 正确模型 = **「这一天的抓取成功跑过了吗」**（进度标记），与 `_fund_holdings_progress` 同构。
      源头行数仍存下来，**只作观测/告警**，不作判据。
    """
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {PROGRESS_TABLE} (
            day            TEXT PRIMARY KEY,
            src_codes      INTEGER,
            local_nonnull  INTEGER,
            updated_at     TEXT
        )""")
    conn.commit()
    # 一次性播种: 表为空时, 把「已达标」的历史日标为已完成, 避免把 2604 个交易日全部重跑一遍。
    if conn.execute(f"SELECT COUNT(*) FROM {PROGRESS_TABLE}").fetchone()[0] == 0:
        seeded = conn.execute(f"""
            INSERT OR IGNORE INTO {PROGRESS_TABLE}(day, src_codes, local_nonnull, updated_at)
            SELECT date, NULL, n, datetime('now','localtime') FROM (
                SELECT date, SUM(total_mv IS NOT NULL) AS n, COUNT(*) AS t
                FROM stock_daily_qfq WHERE NOT ({EXCLUDE_NON_VALUED})
                GROUP BY date)
            WHERE t > 0 AND (n * 1.0 / t) >= {COVERAGE_MIN}""").rowcount
        conn.commit()
        print(f"  [{PROGRESS_TABLE}] 已播种 {seeded} 个交易日为「已完成」（原 0 行）", flush=True)


def already_done(conn: sqlite3.Connection, day: str) -> bool:
    """该日的估值抓取**是否已成功跑过**（#178：进度标记，不看覆盖率）。

    ⚠ 原实现 `return n > 0`（有 1 行非空即判整天完成）⇒ 09-16 只有 6/6,873 也被判完成
      ⇒ 缺口永久固化、覆盖率呈锯齿（75.8% → 21.7% → 0.1% → 75.7% → 65.9%）。
    ⚠ 中间版本改成「覆盖率 + 三时代硬编码阈值」—— **那条诊断也是错的**（见 EXCLUDE_NON_VALUED 上方）。
    ★ 现版：**只看进度表**。一天要么「抓取成功跑过」（写标记），要么「没跑过」（重跑）。
    """
    return conn.execute(
        f"SELECT 1 FROM {PROGRESS_TABLE} WHERE day=?", (day,)).fetchone() is not None


def mark_done(conn: sqlite3.Connection, day: str, src_codes: int | None) -> None:
    n = conn.execute("SELECT COUNT(*) FROM stock_daily_qfq WHERE date=? AND total_mv IS NOT NULL",
                     (day,)).fetchone()[0]
    conn.execute(f"INSERT OR REPLACE INTO {PROGRESS_TABLE}(day, src_codes, local_nonnull, updated_at) "
                 f"VALUES (?,?,?,datetime('now','localtime'))", (day, src_codes, n))
    conn.commit()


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

    conn = sqlite3.connect(DB); conn.execute("PRAGMA busy_timeout=30000")
    ensure_cols(conn)
    ensure_progress_table(conn)
    todo = [d for d in days if not already_done(conn, d)]
    if args.limit:
        todo = todo[:args.limit]
    print(f"交易日 {len(days)} 个, 待回补 {len(todo)} 个  @ {datetime.now():%Y-%m-%d %H:%M:%S}",
          flush=True)

    upd = ("UPDATE stock_daily_qfq SET total_mv=?, circ_mv=?, pe_ttm=?, pb=? "
           "WHERE code=? AND date=?")
    done = skipped = failed = 0
    t0 = time.time()
    for i, day in enumerate(todo):
        try:
            rows = fetch_day(pro, day)
            if rows:
                conn.executemany(upd, [(mv, cmv, pe, pb, code, day)
                                       for code, mv, cmv, pe, pb, ts_, fs_ in rows])
                conn.commit()
                mark_done(conn, day, len(rows))     # #178: 写进度标记
                done += 1
            else:
                skipped += 1
        except Exception as e:
            failed += 1
            es = str(e)
            if "每分钟" in es or "频率" in es or "limit" in es.lower() or "限" in es:
                print(f"  ⚠ 限流({es[:60]}) @ {datetime.now():%H:%M:%S}, 退避 {RATE_BACKOFF}s",
                      flush=True)
                time.sleep(RATE_BACKOFF)
                continue
            if failed <= 10:
                print(f"  ✗ {day}: {type(e).__name__} {es[:80]}", flush=True)
        if (i + 1) % 100 == 0:
            rate = (i + 1) / max(time.time() - t0, 1e-9)
            print(f"  进度 {i+1}/{len(todo)} done={done} skip={skipped} fail={failed} "
                  f"({rate:.1f}日/s) @ {datetime.now():%H:%M:%S}", flush=True)
        time.sleep(MIN_INTERVAL)

    # 末步: stocks 表 total_shares/float_shares 存最新「已发布」交易日快照(万股→股, ×10000)。
    # days[-1] 可能是今天(未收盘/未发布), daily_basic 返回空 → 从后往前找第一个有数据的交易日。
    try:
        share_rows = []
        for d in reversed(days):
            share_rows = fetch_day(pro, d)
            if share_rows:
                break
        conn.executemany(
            "UPDATE stocks SET total_shares=?, float_shares=? WHERE code=?",
            [(ts_ * 10000.0 if ts_ is not None else None,
              fs_ * 10000.0 if fs_ is not None else None, code)
             for code, _mv, _cmv, _pe, _pb, ts_, fs_ in share_rows])
        n_st = sum(1 for _c, _m, _cm, _p, _b, ts_, _f in share_rows if ts_ is not None)
        conn.commit()
        print(f"stocks.total_shares/float_shares 已写最新快照({n_st} 只有股本)", flush=True)
    except Exception as e:
        print(f"⚠ stocks 股本快照写入失败: {type(e).__name__} {str(e)[:80]}", flush=True)

    print(f"完成: done={done} skip={skipped} fail={failed} 耗时 {(time.time()-t0)/60:.1f}min",
          flush=True)
    conn.close()


if __name__ == "__main__":
    main()
