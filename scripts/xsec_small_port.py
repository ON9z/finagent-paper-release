# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 横截面相对强弱逆【小组合版】（⚠️ 适配 500 万账户）。

## ⚠️ 为什么（⚠️ 因子已验证但资金占用大）
```
⭐ 因子已过四重纪律：⭐ 单调 · OOS更强 · 60%品种正 · 毛t=+3.93
⚠️ 但 ⚠️ **它要同时持【全部 79 个品种】** ⇒ ⚠️ **保证金爆掉**
⇒ ⭐ **本器测：⭐ 每日只取最极端的 K 个品种**（⚠️ K=2/3/5/8/12）✓
```
## ⚠️ 关键（⚠️ 严格前视）
| 项 | 时点 |
|---|---|
| ⭐ 排序 | ⭐ **用 `t−1` 的 rel** |
| ⭐ 入场 | ⭐ **`t` 开盘** |
| ⭐ 出场 | ⭐ **`t` 收盘** |
"""
from __future__ import annotations

import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
NAV = 5_000_000


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 横截面逆 小组合版（⚠ 适配 500 万账户）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    syms = [s for s in syms if s not in DEAD]
    px = {}
    for s in syms:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
    # ⭐ 流动性 + 一手名义（⚠️ 用于资金估算）
    liq, notional = {}, {}
    for s in syms:
        rows = list(mc.execute(
            "SELECT close, volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)))
        v = [r[1] for r in rows if r[1]]
        liq[s] = sum(v) / len(v) if v else 0.0
        c = [r[0] for r in rows if r[0]]
        notional[s] = (sum(c) / len(c)) if c else 0.0
    mc.close()
    days = sorted({d for s in syms for d in px[s]})
    print("  ⭐ 交易日 = %d · 品种 = %d" % (len(days), len(syms)))
    # ⭐ 逐日：算 rel 并取极端 K 个
    daily = []
    for i in range(1, len(days)):
        d0, d1 = days[i - 1], days[i]
        row = []
        for s in syms:
            a, b = px[s].get(d0), px[s].get(d1)
            if not a or not b or not a[0] or not a[1] or not b[0] or not b[1]:
                continue
            s0 = a[1] / a[0] - 1.0
            s1 = b[1] / b[0] - 1.0
            if abs(s0) > 0.20 or abs(s1) > 0.20:
                continue
            row.append((s, s0, s1))
        if len(row) < 8:
            continue
        avg = sum(x[1] for x in row) / len(row)
        rel = sorted(((s, s0 - avg, s1) for s, s0, s1 in row),
                     key=lambda x: -abs(x[1]))
        daily.append((d1, rel))
    print("  ⭐ 有效交易日 = %d" % len(daily))
    print()
    # ── ① 不同 K（⚠️ 每品种 1 单位）
    print("  ── ① ⭐ 每日取最极端 K 个（⚠ 每品种等权 · 1 单位）──")
    print("     %-8s %8s %14s %9s %10s %14s" % ("K", "笔数", "每笔净", "t", "胜率", "日均"))
    print("     " + "-" * 72)
    for K in (2, 3, 5, 8, 12, 20, 40):
        per = []
        for d1, rel in daily:
            sel = rel[:K]
            for s, r, s1 in sel:
                per.append((-1.0 if r > 0 else 1.0) * s1 - COST)
        m, t, n = st(per)
        win = sum(1 for y in per if y > 0) / n if per else 0
        dmean = m * K
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     K=%-6d %8d %+13.4f%% %+8.2f %9.1f%% %+13.4f%% %s"
              % (K, n, m * 100, t, win * 100, dmean * 100, vd))
    print()
    # ── ② 加阈值（⭐ 只做 |rel| 大的）
    print("  ── ② ⭐ 加阈值（⚠ 只做 |rel| ≥ 阈值 的前 K 个）──")
    print("     %-10s %8s %14s %9s" % ("阈值/K", "笔数", "每笔净", "t"))
    print("     " + "-" * 46)
    for thr in (0.010, 0.015, 0.020):
        for K in (3, 5, 8):
            per = []
            for d1, rel in daily:
                sel = [x for x in rel[:K] if abs(x[1]) >= thr]
                for s, r, s1 in sel:
                    per.append((-1.0 if r > 0 else 1.0) * s1 - COST)
            if len(per) < 100:
                continue
            m, t, n = st(per)
            vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
            print("     ≥%.0f%%/K=%-4d %8d %+13.4f%% %+8.2f %s"
                  % (thr * 100, K, n, m * 100, t, vd))
    print()
    # ── ③ 资金估算（⚠️ 用 real notional）
    print("  ── ③ ⭐ 资金估算（⚠ K=5 · 每品种 1 手）──")
    for K in (3, 5, 8):
        costs = []
        for d1, rel in daily:
            tot = 0.0
            for s, r, s1 in rel[:K]:
                ntl = notional.get(s, 0)
                if ntl > 0:
                    tot += ntl * 0.09      # ⚠️ 保证金 ≈ 9%
            costs.append(tot)
        avg = sum(costs) / len(costs) if costs else 0
        print("     ⭐ K=%-3d 平均保证金占用 ≈ **%9.0f 元**（%.2f%% NAV）"
              % (K, avg, avg / NAV * 100))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    per = []
    for d1, rel in daily:
        for s, r, s1 in rel[:5]:
            per.append((-1.0 if r > 0 else 1.0) * s1 - COST)
    m, t, n = st(per)
    dm = sum(sum((-1.0 if r > 0 else 1.0) * s1 - COST for _, r, s1 in rel[:5])
             for _, rel in daily) / len(daily)
    print("     ⭐ K=5：每笔 %+.4f%% · t=%+.2f · ⭐ **日均组合收益 %+.4f%%**" % (m * 100, t, dm * 100))
    print("     ⭐ 若 60 个交易日 ⇒ 累计 ≈ **%+.2f%%**" % (dm * 60 * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **每品种 1 手**（⚠️ 未按风险预算分配）")
    print("     ② ⚠ **保证金按 9%% 估**（⚠️ Fuyao 给了逐品种官方率）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
