# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 跨市场：⭐ 股指/国债期货 ⇒ 商品？（⚠ 我唯一没碰的数据类型）。

## 为什么（⚠ 逻辑）
⭐ **库里除了商品，还有【股指期货】**（`IC` `IF` `IH`）与**【国债期货】**（`T` `TF`）⇒
⭐ **而它们代表"股票风险偏好"与"利率/流动性"** ⇒ ⭐ **理论上领先商品** ✓
⚠️ **我 48 轮只测过【商品内部】** ⇒ ⛔ **从未跨市场** ✓

## ⚠ 纪律（⚠ 按刚总结的经验值）
```
⭐ 门坎：⭐ **全样本 |t| 必须 > 3.5**（⚠ 否则直接丢 · ⛔ 不做 OOS）
⭐ 若过门坎 ⇒ 再剔污染 + OOS
```
⚠️ **信号全部【滞后 1 日】**（⚠ `X(d)→商品(d+1)`）⇒ ⛔ 无前视 ✓
"""
from __future__ import annotations

import argparse
import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST_RT = 0.000364


def ac(xs: list, ys: list) -> tuple:
    n = min(len(xs), len(ys))
    if n < 30:
        return (0.0, 0.0)
    mx, my = sum(xs[:n]) / n, sum(ys[:n]) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs[:n], ys[:n]))
    s1 = math.sqrt(sum((x - mx) ** 2 for x in xs[:n]))
    s2 = math.sqrt(sum((y - my) ** 2 for y in ys[:n]))
    c = cov / (s1 * s2) if s1 * s2 else 0.0
    t = c * math.sqrt((n - 2) / max(1e-9, 1 - c * c)) if abs(c) < 1 else 0.0
    return (c, t)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    # ⭐ 跨市场源：股指 + 国债
    leads = ["IC", "IF", "IH", "T", "TF"]
    print("⭐⭐⭐⭐⭐ 跨市场：股指/国债期货 ⇒ 商品（⚠ 唯一没碰的数据类型）")
    print("═" * 104)
    print("  ⭐ 门坎（⚠ 按新经验值）：⭐ **全样本 |t| > 3.5** 才值得做 OOS")
    print()
    # ⭐ 商品等权指数
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 1200 "
        "ORDER BY c DESC LIMIT 40")]
    bydate = collections.defaultdict(list)
    for s in syms:
        rows = list(conn.execute(
            "SELECT trade_date, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
        prev = None
        for d, c in rows:
            if c and prev:
                r = c / prev - 1.0
                if abs(r) < 0.15:
                    bydate[d].append(r)
            prev = c if c else prev
    idx = {d: sum(v) / len(v) for d, v in bydate.items() if len(v) >= 10}
    print("  ⭐ 商品指数 = **%d** 个品种等权 · 序列 %d 日" % (len(syms), len(idx)))
    print()
    print("  %-6s %14s %10s %10s %10s %s"
          % ("源", "序列", "样本", "相关", "t", "判定"))
    print("  " + "─" * 62)
    hits = []
    for L in leads:
        rows = list(conn.execute(
            "SELECT trade_date, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (L,)))
        if len(rows) < 500:
            continue
        lr = {}
        prev = None
        for d, c in rows:
            if c and prev:
                r = c / prev - 1.0
                if abs(r) < 0.15:
                    lr[d] = r
            prev = c if c else prev
        ds = sorted(set(lr) & set(idx))
        if len(ds) < 300:
            continue
        # ⭐ X(d) ⇒ 商品(d+1)
        xs, ys = [], []
        for i in range(len(ds) - 1):
            xs.append(lr[ds[i]])
            ys.append(idx[ds[i + 1]])
        c, t = ac(xs, ys)
        vd = "⭐⭐ 过门坎" if abs(t) > 3.5 else ("⚠ 未过" if abs(t) > 2 else "—")
        if abs(t) > 3.5:
            hits.append((L, c, t, len(xs)))
        print("  %-6s %14d %10d %+9.4f %+9.2f %s" % (L, len(lr), len(xs), c, t, vd))
    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    if hits:
        print("     ⭐ **过门坎的源 %d 个**：" % len(hits))
        for L, c, t, n in hits:
            print("        ⭐ %s ⇒ 相关 %+.4f · t=%+.2f · n=%d" % (L, c, t, n))
        print("     ⇒ ⭐ **下一步：剔污染 + OOS**")
    else:
        print("     ⛔ **无一过门坎（|t|>3.5）** ⇒ ⭐ **跨市场领先【无效】**")
        print("     ⚠ 按新纪律 ⇒ ⛔ **直接丢弃，⛔ 不做 OOS**（⚠ 省时间）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **商品指数是等权的**（⚠ 未按流动性加权）")
    print("     ② ⚠ **只测了 5 个跨市场源**（⚠ 非穷尽；⚠ 库另有 A 股/债券/基金）")
    print("     ③ ⛔ 本器不下单")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
