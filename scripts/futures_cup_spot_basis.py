# -*- coding: utf-8 -*-
"""⭐⭐⭐ 新数据族【基差 / 期限结构】的真实归因回测 —— ⚠ 只读，⛔ 不写库。

## 为什么这一件是本轮最重要（⚠ 用户问"目前有的和没有的、没考虑到的"）
⭐ **我只查了两类数据**：价格（日线）与持仓量。
⚠ 而 **`akshare` 一直提供**（2026-10-07 实测）：
- `futures_spot_price_daily` ⇒ `spot_price` · `near_contract_price` · `dominant_contract_price`
  ⭐ **⇒ 可以算【基差】与【期限结构斜率】** —— 而这两个是**有文献支持的**因子族 ✓
- `futures_inventory_em` / `futures_*_warehouse_receipt` ⇒ **库存 / 仓单** ✓
- `futures_*_position_rank` ⇒ **会员持仓排名** ✓
⇒ ⛔ 所以我先前说「只有价格」是**我自己没去查**，⛔ 不是数据不存在 ✓

## 本器要回答（⚠ 与已验证族**同尺子**）
⭐ **基差 / carry 族在留出段是正还是负？**（⚠ 与 `rev_5` 熄火、`mom` 巨崩对照）

## 口径（⚠ 写死，⛔ 不留隐含选择）
- **basis** = `(spot − dominant) / dominant`（⚠ 现货升水为正 ⇒ 做多）
- **carry** = `(near − dominant) / dominant`（⚠ 近月升水 ⇒ 做多）
  ⚠ 两者都按**横截面百分位**用（⭐ 与其他族同口径）⇒ 才能与它们比 ✓
- **前瞻收益**：次日收益（⚠ 与 `futures_cup_decay.py` 同口径 ⇒ 可比）
- ⚠ **只用能取到的品种**（⚠ 现货价表覆盖不全 ⇒ 如实报覆盖数）✓
"""
from __future__ import annotations

import argparse
import collections
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_cup_spot_basis.csv")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="20210101")
    ap.add_argument("--end", default="20261007")
    ap.add_argument("--topn", type=int, default=5)
    a = ap.parse_args()

    import akshare as ak
    import warnings
    warnings.filterwarnings("ignore")

    # ⚠ 现货价/基差表：按【日】取（⚠ 一次一天，⛔ 无批量接口 ⇒ 只取交易日）
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    days = [r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM futures_daily WHERE trade_date>=? AND trade_date<=? "
        "ORDER BY trade_date", (a.start[:4] + "-" + a.start[4:6] + "-" + a.start[6:],
                                a.end[:4] + "-" + a.end[4:6] + "-" + a.end[6:]))]
    # 次日收益
    fwd: dict[tuple, float] = {}
    rows = list(conn.execute(
        "SELECT symbol, trade_date, close FROM futures_daily WHERE trade_date>=? "
        "ORDER BY symbol, trade_date", (a.start[:4] + "-01-01",)))
    conn.close()
    bys: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in rows:
        if cl:
            bys[sym].append((d, cl))
    for sym, lst in bys.items():
        for i in range(len(lst) - 1):
            # ⚠ lst 元素 = (date, close) ⇒ 索引 1 才是收盘价
            fwd[(sym, lst[i][0])] = lst[i + 1][1] / lst[i][1] - 1.0

    # ⚠ 逐日取基差（⚠ 只取交易日 ⇒ 减少无效调用）
    recs, ok_days, fail = [], 0, 0
    for j, d in enumerate(days):
        ymd = d.replace("-", "")
        try:
            df = ak.futures_spot_price_daily(start_day=ymd, end_day=ymd)
        except Exception:                                      # noqa: BLE001
            fail += 1
            continue
        if df is None or len(df) == 0:
            fail += 1
            continue
        ok_days += 1
        for _, r in df.iterrows():
            sym = str(r.get("symbol", "")).strip()
            sp = r.get("spot_price")
            dom = r.get("dominant_contract_price")
            near = r.get("near_contract_price")
            if not sym or dom in (None, 0) or sp is None:
                continue
            try:
                basis = (float(sp) - float(dom)) / float(dom)
                carry = ((float(near) - float(dom)) / float(dom)
                         if near is not None else None)
            except (TypeError, ValueError):
                continue
            recs.append({"date": d, "symbol": sym, "basis": basis, "carry": carry,
                         "fwd": fwd.get((sym, d))})
        if (j + 1) % 200 == 0:
            print("  … %d/%d 日（成功 %d 失败 %d）" % (j + 1, len(days), ok_days, fail))

    print("\n⭐ 新数据族【基差 / 期限结构】归因回测")
    print("═" * 78)
    print("  取数：成功 %d 日 · 失败 %d 日 · 记录 %d 条" % (ok_days, fail, len(recs)))
    covered = sorted({r["symbol"] for r in recs})
    print("  覆盖品种 %d 个：%s" % (len(covered), " ".join(covered[:24])))
    if not recs:
        print("⛔ 无记录 ⇒ 无法回测")
        return 2
    OUT.write_text("date,symbol,basis,carry,fwd\n" + "\n".join(
        "%s,%s,%.6f,%s,%s" % (r["date"], r["symbol"], r["basis"],
                              "" if r["carry"] is None else "%.6f" % r["carry"],
                              "" if r["fwd"] is None else "%.6f" % r["fwd"])
        for r in recs), encoding="utf-8")

    # ── 逐年：按横截面百分位取前 N，等权，吃次日收益 ──
    byd: dict[str, list] = collections.defaultdict(list)
    for r in recs:
        byd[r["date"]].append(r)
    print()
    print("  %-6s %10s %14s %14s %10s" % ("年份", "基准", "basis 超额", "carry 超额", "样本日"))
    print("  " + "─" * 60)
    years = sorted({d[:4] for d in byd})
    for y in years:
        ds = [d for d in byd if d.startswith(y)]
        if len(ds) < 30:
            continue
        b_all: list[float] = []
        res: dict[str, list] = {"basis": [], "carry": []}
        for d in ds:
            lst = [r for r in byd[d] if r["fwd"] is not None]
            if len(lst) < 6:
                continue
            b_all.append(sum(r["fwd"] for r in lst) / len(lst))       # ⚠ 基准 = 当日可得的全体
            for key in ("basis", "carry"):
                cand = [r for r in lst if r.get(key) is not None]
                if len(cand) < 6:
                    continue
                cand.sort(key=lambda r: -r[key])
                res[key].append(sum(r["fwd"] for r in cand[:a.topn]) / a.topn)
        if not b_all:
            continue
        bench = sum(b_all) / len(b_all) * 250
        row = "  %-6s %+9.2f%%" % (y, bench * 100)
        for key in ("basis", "carry"):
            if len(res[key]) >= 20:
                ex = (sum(res[key]) / len(res[key]) - sum(b_all) / len(b_all)) * 250
                row += " %+13.2f%%" % (ex * 100)
            else:
                row += " %13s" % "—"
        print(row + " %9d" % len(b_all))
    print()
    print("  ⚠ 上表是**【年化超额】**（族 − 当日可得全体基准）⇒ ⭐ 看 alpha 的**符号** ✓")
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 现货价表**覆盖不全**（⚠ 只 %d 个品种）⇒ 基准是「当日可得全体」，⛔ 非全市场" % len(covered))
    print("     ② ⚠ 逐日取数 ⇒ 若某日接口失败，该日**整天缺失**（⚠ 已报成功/失败日数）")
    print("     ③ ⚠ 未计成本；主连未复权 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
