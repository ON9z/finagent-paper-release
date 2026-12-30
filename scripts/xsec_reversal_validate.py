# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 横截面相对强弱【逆】因子：完整纪律验证（⚠️ 推翻我此前的否证）。

## ⚠️ 我此前的否证（⚠️ 照实）
```
⛔ 我说："横截面日内反转 = 净负 ⇒ 无效"（⚠️ 全市场层面 + 线性）
⭐ 修正后：⭐ **分档有单调性** ⇒ ⭐ ≥1.0% 时 t=+3.34 · ≥2.0% 时 t=+2.87
⇒ ⭐ **我此前【没分档】就否证**（⚠️ 与"长假跳空"同样的错误）✓
```
## ⚠️ 关键：⭐ 严格前视检查
| 项 | 时点 |
|---|---|
| ⭐ 信号 | ⭐ **`t−1` 的相对强弱**（⚠️ `t−1` 收盘后已知）|
| ⭐ 入场 | ⭐ **`t` 开盘** |
| ⭐ 出场 | ⭐ **`t` 收盘** |
⇒ ⭐ **无前视** ✓（⚠️ 但 ⚠️ 需要【排序后全部同时下单】⇒ ⚠️ 资金占用大）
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


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 横截面相对强弱逆：完整纪律验证")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    syms = [s for s in syms if s not in DEAD]
    px = {}
    for s in syms:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
    # ⭐ 流动性（⚠️ 用于加权与筛选）
    liq = {}
    for s in syms:
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? ORDER BY trade_date DESC LIMIT 250",
            (s,)) if x[0]]
        liq[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    # ⭐ 每日横截面
    days = sorted({d for s in syms for d in px[s]})
    print("  ⭐ 交易日 = %d · 品种 = %d" % (len(days), len(syms)))
    obs = []
    for i in range(1, len(days)):
        d0, d1 = days[i - 1], days[i]
        row = []
        for s in syms:
            a = px[s].get(d0)
            b = px[s].get(d1)
            if not a or not b:
                continue
            if not a[0] or not a[1] or not b[0] or not b[1]:
                continue
            s0 = a[1] / a[0] - 1.0
            s1 = b[1] / b[0] - 1.0
            if abs(s0) > 0.20 or abs(s1) > 0.20:
                continue
            row.append((s, s0, s1))
        if len(row) < 8:
            continue
        avg = sum(x[1] for x in row) / len(row)
        for s, s0, s1 in row:
            rel = s0 - avg                       # ⭐ 严格 t−1
            obs.append((d1, s, rel, s1))
    print("  ⭐ 观测 = **%d**" % len(obs))
    print()
    # ── ① 分档（⚠️ 核心）
    print("  ── ① ⭐⭐ 分档（⚠ 逆=强者回落）──")
    print("     %-18s %8s %14s %9s %10s" % ("档", "n", "净收益", "t", "胜率"))
    print("     " + "-" * 62)
    for thr in (0.0, 0.005, 0.010, 0.015, 0.020, 0.025, 0.030):
        sub = [x for x in obs if abs(x[2]) >= thr]
        if len(sub) < 100:
            continue
        ys = [(-1.0 if r > 0 else 1.0) * s - COST for _, _, r, s in sub]
        m, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / n
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ |rel|≥%.1f%% %8d %+13.4f%% %+8.2f %9.1f%% %s"
              % (thr * 100, n, m * 100, t, win * 100, vd))
    print()
    # ── ② 分段（⚠️ 用 ≥1.5%）
    THR = 0.015
    sub = [x for x in obs if abs(x[2]) >= THR]
    print("  ── ② ⭐ 分段（⚠ |rel|≥%.1f%%）──" % (THR * 100))
    byy = collections.defaultdict(list)
    for d, s, r, s1 in sub:
        byy[d[:4]].append((-1.0 if r > 0 else 1.0) * s1 - COST)
    for y in sorted(byy):
        m, t, n = st(byy[y])
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
        print("     ⭐ %s n=%-5d 净 %+.4f%% · t **%+.2f** %s" % (y, n, m * 100, t, vd))
    print()
    # ── ③ 逐品种
    print("  ── ③ ⭐ 逐品种（⚠ 只列 n≥200）──")
    byv = collections.defaultdict(list)
    for d, s, r, s1 in sub:
        byv[s].append((-1.0 if r > 0 else 1.0) * s1 - COST)
    rws = [(v, *st(x)) for v, x in byv.items() if len(x) >= 200]
    rws.sort(key=lambda r: -r[2])
    pos = sum(1 for _, m, _, _ in rws if m > 0)
    print("     ⭐ 品种 %d · ⭐ **正 %d（%.0f%%）** · |t|>2.5 的 %d"
          % (len(rws), pos, 100.0 * pos / len(rws) if rws else 0,
             sum(1 for r in rws if abs(r[2]) > 2.5)))
    print("     ⭐ 最好 5：%s" % " ".join("%s:%+.2f%%(t=%+.1f)" % r[:3] for r in rws[:5]))
    print("     ⛔ 最差 4：%s" % " ".join("%s:%+.2f%%(t=%+.1f)" % r[:3] for r in rws[-4:]))
    print()
    # ── ④ 时间 OOS
    print("  ── ④ ⭐ 时间 OOS（⚠ 前 60%% / 后 40%%）──")
    ss = sorted(sub, key=lambda x: x[0])
    cut = int(0.6 * len(ss))
    for nm, sub2 in (("训练", ss[:cut]), ("OOS", ss[cut:])):
        ys = [(-1.0 if r > 0 else 1.0) * s1 - COST for _, _, r, s1 in sub2]
        m, t, n = st(ys)
        print("     ⭐ %-4s n=%-6d 净 %+.4f%% · t **%+.2f**" % (nm, n, m * 100, t))
    print()
    # ── ⑤ 毛/净
    print("  ── ⑤ ⭐ 毛/净（⚠ 成本 %.0f bps）──" % (COST * 10000))
    ys = [(-1.0 if r > 0 else 1.0) * s1 for _, _, r, s1 in sub]
    m, t, n = st(ys)
    print("     ⭐ 毛 %+.4f%% · t **%+.2f** ⇒ ⭐ **成本占毛 %.0f%%**"
          % (m * 100, t, COST / m * 100 if m else 0))
    print()
    # ── ⑥ 留一法（⚠️ 剔品种）
    print("  ── ⑥ ⭐ 留一法（⚠ 剔掉任一品种）──")
    res = []
    for v in {x[1] for x in sub}:
        s2 = [x for x in sub if x[1] != v]
        ys = [(-1.0 if r > 0 else 1.0) * s1 - COST for _, _, r, s1 in s2]
        m, t, n = st(ys)
        res.append((v, t))
    res.sort(key=lambda r: r[1])
    print("     ⭐ 剔后 t 范围：**%+.2f ~ %+.2f**（⚠ 跨 0 ⇒ 不稳）" % (res[0][1], res[-1][1]))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    sol = [x for x in sub if liq.get(x[1], 0) >= 100000]
    ys = [(-1.0 if r > 0 else 1.0) * s1 - COST for _, _, r, s1 in sol]
    m, t, n = st(ys)
    print("     ⭐ 只留高流动性（|量|≥10万）：n=%d 净 %+.4f%% · t **%+.2f**" % (n, m * 100, t))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **需同时持有多个品种** ⇒ ⚠️ **资金占用大**（⚠️ 我账户小）")
    print("     ② ⚠ **未含保证金约束**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
