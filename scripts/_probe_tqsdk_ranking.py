# -*- coding: utf-8 -*-
"""天勤「会员持仓排名」小探针（2026-09-20，到期前 8 天）—— **全量抢拉前的端到端验证**。

## 为什么先探针
全量是**长任务**（88 品种 × 6 年），而本项目有 `finagent-bg-task-kill-gotcha`
（**后台重活被 harness 守卫杀**）的实伤 ⇒ **必须先小验证**，否则可能白跑 8 天。

## 探针要一次答清的 5 件事
1. **`ranking_type` 三榜（VOLUME/LONG/SHORT）是否各需一次调用**
   —— 记忆说「一张表同时含三榜」，但 API 要 `ranking_type` ⇒ **若真需 3 次，全量成本 ×3**。
2. **列结构**（哪些字段、三榜是否不同列）
3. **单次调用耗时**（决定全量可行性）
4. **落库 + 幂等**（建 `futures_member_ranking`，幂等键 `(symbol,trade_date,ranking_type,broker)`）
5. **历史边界复核**（合约在其主力期才有数据）

## ⚠ 实测订正（2026-09-20，写之前先跑出来的）
- `ranking_type` **必须大写**（`'VOLUME'/'LONG'/'SHORT'`）—— 记忆里的小写会抛异常
- `start_dt` **不接受 str** ⇒ 必须传 `datetime.date`
- `days=N` = **从 start_dt 起的 N 个交易日**（返回 `N × 20` 行，20 会员/日）

## 用法
    python scripts/_probe_tqsdk_ranking.py            # 默认 SHFE.rb2410 × 5 日
    python scripts/_probe_tqsdk_ranking.py --apply    # 落库（默认只读，不写）
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

DDL = """
CREATE TABLE IF NOT EXISTS futures_member_ranking (
    symbol       TEXT NOT NULL,   -- 具体合约(天勤口径), 如 SHFE.rb2410
    exchange     TEXT NOT NULL,
    instrument   TEXT NOT NULL,   -- 合约代码(无交易所前缀)
    trade_date   TEXT NOT NULL,   -- YYYY-MM-DD
    ranking_type TEXT NOT NULL,   -- VOLUME / LONG / SHORT
    broker       TEXT NOT NULL,   -- 会员(经纪商)
    rank         INTEGER,         -- volume_ranking / long_ranking / short_ranking
    qty          REAL,            -- volume / long_oi / short_oi(随 ranking_type)
    qty_change   REAL,            -- *_change
    collected_at TEXT,
    PRIMARY KEY (symbol, trade_date, ranking_type, broker)
)
"""


def _auth():
    u = p = None
    try:
        for ln in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"),
                       encoding="utf-8", errors="replace"):
            if ln.startswith("TQ"):
                k, _, v = ln.partition("=")
                k = k.strip(); v = v.strip().strip('"').strip("'")
                if k.endswith("USER"):
                    u = v
                if k.endswith("PASS") or k.endswith("PASSWORD"):
                    p = v
    except Exception:
        pass
    return u, p


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="SHFE.rb2410")
    ap.add_argument("--start", default="2024-03-01")
    ap.add_argument("--days", type=int, default=5)
    ap.add_argument("--apply", action="store_true", help="真落库(默认只读)")
    a = ap.parse_args()

    from tqsdk import TqApi, TqAuth
    u, p = _auth()
    print(f"[probe] 凭据: user={'有' if u else '无'} pass={'有' if p else '无'}（长度 {len(u or '')}/{len(p or '')}，不打印值）")
    if not (u and p):
        print("[probe] ⚠ 无凭据 ⇒ 退出"); return 2

    y, m, d = (int(x) for x in a.start.split("-"))
    api = TqApi(auth=TqAuth(u, p))
    frames = {}
    try:
        for rt in ("VOLUME", "LONG", "SHORT"):
            t0 = time.time()
            df = api.query_symbol_ranking(a.symbol, rt, a.days, date(y, m, d))
            el = time.time() - t0
            frames[rt] = df
            cols = list(df.columns)
            print(f"[probe] {rt:<6} {len(df):>4} 行 / {el:5.2f}s  列={cols}")
    finally:
        api.close()

    # 三榜列差异 ⇒ 判「是否各需一次调用」
    print("\n[probe] === 三榜是否各需一次调用 ===")
    base = set(frames["VOLUME"].columns)
    same = all(set(frames[k].columns) == base for k in frames)
    print(f"  三榜列集合相同? {same}  ⇒ {'**各需一次调用**(列不同)' if not same else '列相同 ⇒ 可能可合并，但 API 仍要 ranking_type 参数'}")

    if not a.apply:
        print("\n[probe] 只读模式（加 --apply 落库）")
        return 0

    # 落库 + 幂等
    import pandas as pd
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute("PRAGMA busy_timeout=60000")
    conn.executescript(DDL)
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    ins = 0
    net = 0
    for rt, df in frames.items():
        if df is None or len(df) == 0:
            continue
        df = df.copy()
        df["trade_date"] = df["datetime"].astype(str).str[:10].str.replace("-", "", regex=False)
        df["trade_date"] = pd.to_datetime(df["trade_date"], format="%Y%m%d").dt.strftime("%Y-%m-%d")
        rk = {"VOLUME": "volume_ranking", "LONG": "long_ranking", "SHORT": "short_ranking"}[rt]
        qy = {"VOLUME": "volume", "LONG": "long_oi", "SHORT": "short_oi"}[rt]
        qc = {"VOLUME": "volume_change", "LONG": "long_change", "SHORT": "short_change"}[rt]
        rows = [(r.get("symbol"), r.get("exchange_id"), r.get("instrument_id"), r.get("trade_date"),
                 rt, r.get("broker"), r.get(rk), r.get(qy), r.get(qc), now)
                for _, r in df.iterrows()]
        # ⚠ 2026-09-20 修：原用 `conn.total_changes` 增量报「本次写入 N 行」，
        #   但 `INSERT OR REPLACE` **即使只是替换**也算 changes ⇒ 幂等重跑会报「又写了 300 行」，
        #   让人误以为重复插入（**实测暴露**：第 2 次仍报 300，而表内行数没变）。
        #   ⇒ 改为**同时报「净增」**（表内行数差），那才是判断幂等的正确指标。
        _n_before = conn.execute("SELECT COUNT(*) FROM futures_member_ranking").fetchone()[0]
        before = conn.total_changes
        conn.executemany("INSERT OR REPLACE INTO futures_member_ranking VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
        conn.commit()
        _n_after = conn.execute("SELECT COUNT(*) FROM futures_member_ranking").fetchone()[0]
        ins += conn.total_changes - before
        net += _n_after - _n_before
    n = conn.execute("SELECT COUNT(*) FROM futures_member_ranking").fetchone()[0]
    print(f"\n[probe] 落库: changes={ins} 行（含替换）· **净增={net} 行** · 表内 {n:,} 行")
    print(f"         ⇒ 幂等判据看**净增**（重跑应为 0）")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
