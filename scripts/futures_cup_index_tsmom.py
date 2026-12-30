# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 全市场时序动量/反转指数（⚠ 6 年 · 从未试过）。

## 为什么（⚠ 逻辑与文献）
⭐ **CTA / 时序动量**是**最经得起检验**的策略族（⚠ 数十年、跨市场）⇒
⭐ **而我 48 轮只测过【横截面】与【单品种时序】** ⇒ ⛔ **从未测过【全市场等权指数的时序】** ✓

## ⚠ 信号（⚠ 严格时序 · 留日期 · 支持 OOS）
```
⭐ idx(d) = 所有品种 d 日收益的【等权平均】
⭐ 信号 = idx 的过去 k 日累计收益（⚠ 动量）或取负（⚠ 反转）
⭐ 目标 = idx 的未来 m 日累计收益
```
⚠️ **判据**：⭐ **t 显著 + OOS 同号 + 效应量 > 成本** ✓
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
    if n < 20:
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
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily GROUP BY symbol "
        "HAVING c > 1200 ORDER BY c DESC LIMIT 40")]
    print("⭐⭐⭐⭐⭐ 全市场等权时序动量/反转（⚠ 6 年 · 从未试过）")
    print("═" * 104)
    print("  ⭐ 品种 **%d** 个" % len(syms))
    # ⭐ 建等权日收益序列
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
    conn.close()
    idx = sorted((d, sum(v) / len(v)) for d, v in bydate.items() if len(v) >= 10)
    print("  ⭐ 指数序列 **%d** 个交易日（%s ~ %s）" % (len(idx), idx[0][0], idx[-1][0]))
    print()
    # ⭐ 各 (k, m) 组合
    print("  ── ⭐ 时序动量/反转：⬅ 过去 k 日 ⇒ 未来 m 日 ──")
    print("  %-8s %-8s %8s %12s %12s %10s %s"
          % ("k", "m", "样本", "相关", "t", "OOS t", "判定"))
    print("  " + "─" * 74)
    results = []
    for k in (1, 2, 3, 5, 10, 20):
        for m in (1, 2, 5, 10):
            xs, ys, ds = [], [], []
            for i in range(k, len(idx) - m):
                past = sum(idx[j][1] for j in range(i - k, i))
                fut = sum(idx[j][1] for j in range(i, i + m))
                xs.append(past)
                ys.append(fut)
                ds.append(idx[i][0])
            c, t = ac(xs, ys)
            # ⭐ OOS
            cut = int(0.6 * len(xs))
            c2, t2 = ac(xs[cut:], ys[cut:])
            vd = "⭐ 动量" if c > 0.05 else ("⚠ 反转" if c < -0.05 else "—")
            if abs(t2) > 2.58:
                vd = ("⭐ OOS 动量" if c2 > 0 else "⚠ OOS 反转")
            results.append((k, m, c, t, c2, t2, len(xs)))
            print("  %-8d %-8d %8d %+11.4f %+11.2f %+9.2f %s"
                  % (k, m, len(xs), c, t, t2, vd))
    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    ok = [r for r in results if abs(r[5]) > 2.58]
    if ok:
        print("     ⭐ **OOS 显著的组合 %d 个**：" % len(ok))
        for k, m, c, t, c2, t2, n in ok:
            print("        ⭐ k=%d · m=%d ⇒ OOS 相关 %+.4f · t=%+.2f" % (k, m, c2, t2))
        print("     ⚠ **但必须与成本比较**：⭐ 一次往返 %.4f%%" % (COST_RT * 2 * 100))
    else:
        print("     ⛔ **没有任何 (k,m) 组合的 OOS 显著** ⇒ ⭐ **时序动量/反转在全市场指数上【无效】**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **指数是等权的**（⚠ 未按流动性加权）")
    print("     ② ⚠ **未考虑实际可交易性**（⚠ 要同时持有 30+ 品种）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
