"""修复 `stock_daily_qfq` 2026 年那批污染（**不在 `_2018_tmp` 覆盖范围内**）。

范围（都用「该 code 自身邻日中位 r」当基准判定，不假设链条形状）：
  · 09-09 错位链（002909..002932 段内）
  · `561450↔561460` @2026-09-08
  · `002393↔002394` @2026-09-16 / 09-17

修法（**逐列选源**，不是整行照搬）：
  open/high/low/close/pre_close/volume/amount/change_pct ← `stock_daily`(raw)
      —— 前提是 **r == 1.0**（前复权因子为 1 ⇒ qfq 与 raw 同值）。**r != 1 ⇒ 拒绝写**。
  turnover ← 不能从 raw 取（`stock_daily.turnover` 对这些股票是 0.0，#104 已知问题），
      改为 **`volume / stocks.float_shares`**（实测能复现 qfq 口径：0.010208 vs 0.0102）；
      两者都没有 ⇒ 置 NULL（不伪造）。

⚠ 默认 dry-run；写库需 `--apply`；改前 dump 到 scratch 供回滚；幂等键 (code,date)。
用法:
    python -X utf8 scripts/repair_qfq_2026_fallback.py [--apply]
"""
from __future__ import annotations

import argparse
import csv
import os
import sqlite3
import statistics
import sys
from datetime import datetime

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
SCRATCH = "<EXCLUDED_DATA_ROOT>/scratch"
PRICE_COLS = ["open", "high", "low", "close", "pre_close", "volume", "amount", "change_pct"]
ALL_COLS = PRICE_COLS + ["turnover"]
CAND_DATES = ("2026-09-08", "2026-09-09", "2026-09-16", "2026-09-17")
TOL = 0.005          # qfq 与 raw×r 相对偏差 >0.5% ⇒ 判为可疑行


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=30000")

    # 候选 code —— ⚠ 判据必须是「错位链」的签名，不能只用「重复组」：
    #   · 重复组（同日两 code 全字段相同）**只抓得到链的断点** —— 链里 code N 装的是
    #     code N−1 的**原始值**，与 N−1 自己的 qfq 行并**不相等**（N−1 行装的又是 N−2 的值）。
    #   · 实测：只用重复组，09-09 链的 21 个 code 只检出 002909/002910 两个 ⇒ 会漏 17 行。
    #   ⇒ 改用**精确签名**：`qfq.close` **恰好等于同日别的 code 的 raw close**，
    #     且不等于「自己的 raw × 自己的 r」应有的值。
    cand = set()
    for d in CAND_DATES:
        raw_map: dict[float, list[str]] = {}
        for code, cl in conn.execute(
                "SELECT code, close FROM stock_daily WHERE date=? AND close IS NOT NULL", (d,)):
            raw_map.setdefault(round(float(cl), 6), []).append(code)
        for code, qc in conn.execute(
                "SELECT code, close FROM stock_daily_qfq WHERE date=? AND close IS NOT NULL", (d,)):
            if qc is None:
                continue
            owners = [c for c in raw_map.get(round(float(qc), 6), []) if c != code]
            if owners:
                cand.add(code)
    print(f"候选 code（{len(CAND_DATES)} 个日期上 qfq.close 恰好等于**别的** code 的 raw.close）"
          f"= {len(cand)} 个")

    plan = []
    for code in sorted(cand):
        # 该 code 自身的邻日中位 r（排除候选日期）
        rs = []
        for dt, qc, sc in conn.execute(
                "SELECT q.date,q.close,s.close FROM stock_daily_qfq q JOIN stock_daily s "
                "ON s.code=q.code AND s.date=q.date WHERE q.code=? AND q.date>=? AND q.date<=?",
                (code, "2026-08-01", "2026-09-18")):
            if dt in CAND_DATES or not sc:
                continue
            rs.append(qc / sc)
        if not rs:
            print(f"  · {code}: 无可用邻日 ⇒ 跳过"); continue
        r = statistics.median(rs)
        if abs(r - 1.0) > 1e-6:
            print(f"  · {code}: 邻日中位 r={r:.4f} ≠ 1 ⇒ **拒绝写**（需人工核）"); continue

        raw = conn.execute(
            f"SELECT {','.join(PRICE_COLS)} FROM stock_daily WHERE code=? AND date=?",
            (code, CAND_DATES[1])).fetchone()
        # 逐日处理该 code 在所有候选日期上的可疑行
        for d in CAND_DATES:
            cur = conn.execute(
                f"SELECT {','.join(ALL_COLS)} FROM stock_daily_qfq WHERE code=? AND date=?",
                (code, d)).fetchone()
            if cur is None:
                continue
            rw = conn.execute(
                f"SELECT {','.join(PRICE_COLS)} FROM stock_daily WHERE code=? AND date=?",
                (code, d)).fetchone()
            if rw is None or not rw[PRICE_COLS.index("close")]:
                continue
            want_close = rw[PRICE_COLS.index("close")]
            if abs(cur[ALL_COLS.index("close")] / want_close - 1.0) <= TOL:
                continue                      # 本来就对 ⇒ 不动（幂等）
            fs = conn.execute("SELECT float_shares FROM stocks WHERE code=?", (code,)).fetchone()
            fsv = fs[0] if fs else None
            vol = rw[PRICE_COLS.index("volume")]
            turn = conn.execute("SELECT turnover FROM stock_daily WHERE code=? AND date=?",
                                (code, d)).fetchone()
            turnv = turn[0] if turn and turn[0] not in (None, 0) else (
                round(vol / fsv, 4) if (vol and fsv) else None)
            plan.append((code, d, cur, tuple(rw) + (turnv,)))

    print(f"\n**待修 {len(plan)} 行**")
    for code, d, cur, new in plan[:8]:
        print(f"   {code} {d}  close {cur[ALL_COLS.index('close')]} → {new[ALL_COLS.index('close')]}"
              f"  turnover {cur[ALL_COLS.index('turnover')]} → {new[ALL_COLS.index('turnover')]}")

    if not a.apply:
        print("\n⛔ dry-run（未写库）。写库需 --apply。")
        conn.close(); return 0

    os.makedirs(SCRATCH, exist_ok=True)
    dump = os.path.join(SCRATCH, f"qfq2026_rollback_{datetime.now():%Y%m%d_%H%M%S}.tsv")
    with open(dump, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t"); w.writerow(["code", "date"] + ALL_COLS)
        for code, d, cur, new in plan:
            w.writerow([code, d] + list(cur))
    print(f"改前已 dump 到 {dump}")

    sets = ", ".join(f"{c}=?" for c in ALL_COLS)
    for code, d, cur, new in plan:
        conn.execute(f"UPDATE stock_daily_qfq SET {sets} WHERE code=? AND date=?",
                     tuple(new) + (code, d))
    conn.commit()
    print(f"✅ 已修 {len(plan)} 行")
    conn.close(); return 0


if __name__ == "__main__":
    sys.exit(main())
