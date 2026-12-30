# -*- coding: utf-8 -*-
"""修科创板(688/689) stock_daily volume/amount 100x 膨胀 (存量数据 bug, #229) —— baostock 真值对照版。

根因: 每日管线 fallback 链 sina→baostock→tencent。个别交易日(08-24/25/26/27、09-10/11)Sina 被
HTTP456 限流、baostock 当日未入库, 跌到 tencent; tencent 对科创板返回的 b[5] 已是「股」却被
当「手」×100 → 科创板 volume/amount 放大 100 倍。源已修 (tencent 科创板不 ×100)。本脚本修存量。

为何用 baostock 而非 Sina/itick:
- Sina 是每日管线主源且科创板 volume 本就正确(股), 但 K 线接口单 IP HTTP456 反爬(实测约 114 只
  后即封), 修 620 只必被限流 → 上一版 backfill_star_volume_sina.py 只成了 114 只后 498 只全失败。
- itick 免费套餐已耗尽(429) + 9-19 到期。
- baostock 走独立 socket 通道, 无 Sina 那种 IP 封禁; volume=股/amount=元 本就正确, 与 Sina 完全
  一致; 且 09-10/11 数据现(09-12)已入库。是最干净的修源。

判定: 逐日对照 DB vs baostock, 只覆盖 DB volume > baostock×1.5 的膨胀日期(100x), 正确数据
(vendor 抖动 <3%)不动。close 须一致(0.5% 容差)防日期 off-by-one。

用法:
  python scripts/backfill_star_volume_baostock.py --limit 5
  python scripts/backfill_star_volume_baostock.py --codes 688133,688086
  python scripts/backfill_star_volume_baostock.py
"""
import argparse
import os
import sqlite3
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data.sources.baostock_client import get_stock_daily

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PROGRESS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_backfill_star_volume_baostock.progress")
START = "20260701"   # 覆盖 08-24 起的全部膨胀簇 + 近期上市股 + 余量; 扫描证实 08-24 前无 100x 膨胀
END = "20260912"
OVERWRITE_FACTOR = 1.5   # DB > baostock×1.5 判定 100x 膨胀; 正确(<3%差)不触发
CLOSE_TOL = 0.005        # 日期映射 sanity: close 须一致(0.5% 容差)
SLEEP_S = 0.5            # baostock ≤2 q/s, 留余量


def _cn(d: str) -> str:
    d = str(d).replace("-", "")
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else d


def main(limit, codes_arg):
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=60000")

    if codes_arg:
        codes = [c.strip() for c in codes_arg.split(",") if c.strip()]
    else:
        codes = [r[0] for r in conn.execute(
            "SELECT code FROM stocks WHERE code LIKE '688%' OR code LIKE '689%' ORDER BY code").fetchall()]
    if limit:
        codes = codes[:limit]

    done = set()
    if os.path.exists(PROGRESS):
        with open(PROGRESS, encoding="utf-8") as f:
            done = {x.strip() for x in f if x.strip()}
    todo = [c for c in codes if c not in done]

    print(f"科创板共 {len(codes)} 只, 已完成 {len(done)}, 待处理 {len(todo)}", flush=True)

    n_code = n_bar = 0
    failed = []
    for i, code in enumerate(todo):
        try:
            df = get_stock_daily(code, START, END)
            if df is None or len(df) == 0:
                failed.append(code)
                time.sleep(SLEEP_S)
                continue
            upd = 0
            for _, r in df.iterrows():
                cn = _cn(r.get("date", ""))
                bs_v = float(r.get("volume", 0) or 0)
                bs_a = float(r.get("amount", 0) or 0)
                bs_c = float(r.get("close", 0) or 0)
                if bs_v <= 0 or bs_c <= 0:
                    continue
                row = conn.execute(
                    "SELECT volume, amount, close FROM stock_daily WHERE code=? AND date=?",
                    (code, cn)).fetchone()
                if row is None:
                    continue
                db_v, _db_a, db_c = row
                # 日期对齐 sanity: close 须一致(0.5% 容差)
                if abs(db_c - bs_c) / bs_c > CLOSE_TOL:
                    continue
                if db_v > bs_v * OVERWRITE_FACTOR:
                    conn.execute("UPDATE stock_daily SET volume=?, amount=? WHERE code=? AND date=?",
                                 (bs_v, bs_a, code, cn))
                    upd += 1
            conn.commit()
            n_code += 1
            n_bar += upd
            with open(PROGRESS, "a", encoding="utf-8") as f:
                f.write(code + "\n")
            if upd:
                print(f"[{i + 1}/{len(todo)}] {code} 覆盖 {upd} 根", flush=True)
        except Exception as e:
            conn.rollback()
            failed.append(code)
            print(f"[{i + 1}/{len(todo)}] {code} 异常 {type(e).__name__}: {e}", flush=True)
        time.sleep(SLEEP_S)

    conn.close()
    print(f"\n完成: 处理 {n_code} 只, 覆盖 {n_bar} 根 volume/amount, 失败 {len(failed)} 只", flush=True)
    if failed:
        print("失败码:", ",".join(failed))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--codes", type=str, default=None)
    a = ap.parse_args()
    main(a.limit, a.codes)
